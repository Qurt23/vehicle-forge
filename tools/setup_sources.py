"""Verify and cache the included image encoder. Developer builds remain opt-in."""
from pathlib import Path
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import urllib.request

from tools import encoder_release as release
from vehicle_runtime import platform_support

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "compiler/texture_dictionary"
NAME = release.NAME
TARGET = release.TARGET
RUST = tomllib.loads((SOURCE/"Cargo.toml").read_text())["package"]["rust-version"]
CHANNEL = RUST + ".0-" + TARGET
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# Only reuse explicitly selected, previously verified local builds. A receipt
# supplied alongside an unknown executable cannot establish its provenance.
LOCAL_BUILDS = {
    release.SOURCE_ID: release.SHA256,
    release.PREVIOUS:
        "b03a301e0c5b6d43c3575b6153234177a2294a7a9f3cade355ccadafef23e5c8",
}
TOOLS = {
    "rustup-init.exe": (
        "https://static.rust-lang.org/rustup/archive/1.29.4/x86_64-pc-windows-msvc/rustup-init.exe",
        "0dc87b5146cae6cc2f7dd73ba0c44d5937cdbb50b3937d6a5bb3b9a8f303876b"),
    "vs_BuildTools.exe": (
        "https://download.visualstudio.microsoft.com/download/pr/818333a1-5ddd-4c7f-90ab-8c5c9d9fe944/"
        "83fd908a87523ed6430a7ab69473ff075ee55f04b69d7c6ee0cee1b9a30aa2f0/vs_BuildTools.exe",
        "83fd908a87523ed6430a7ab69473ff075ee55f04b69d7c6ee0cee1b9a30aa2f0"),
}


def cache():
    from compiler.workspace_paths import cache_root
    folder = cache_root(platform_support.local_app_data() / "VehicleForge") / "Compiler"
    if not folder.is_absolute() or folder.resolve() != folder:
        raise ValueError("A local compiler folder without links is required.")
    return folder


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def build_id():
    inputs = {p.relative_to(SOURCE).as_posix():digest(p)
              for p in (SOURCE/"Cargo.lock", SOURCE/"Cargo.toml", *sorted((SOURCE/"src").rglob("*")))
              if p.is_file()}
    return release.source_id(inputs)


def _cached(p):
    from vehicle_runtime.helper_status import capabilities
    try:
        receipt = p.with_suffix(".json")
        if any(f.resolve() != f or not f.is_file() or f.stat().st_nlink != 1 for f in (p, receipt)):
            return False
        record = json.loads(receipt.read_text())
        actual = digest(p)
        if p.parent.name == release.PREVIOUS and actual != LOCAL_BUILDS.get(release.PREVIOUS):
            return False
        if record.get("origin") == "included":
            if p.parent.name != release.SOURCE_ID or actual != release.SHA256:
                return False
            record.pop("origin")
        if record != dict(source=p.parent.name, sha256=actual, target=TARGET):
            return False
        info = capabilities(p)
        if actual == release.SHA256:
            return bool(info and info.get("textureOnly"))
        return info is not None
    except (OSError, ValueError, AttributeError):
        return False


def encoder_path():
    if not platform_support.IS_WINDOWS:
        return platform_support.find_tool(Path(__file__).resolve().parent, NAME)
    root = cache()
    key = build_id()
    if key == release.SOURCE_ID:
        previous = root / release.PREVIOUS / (NAME + ".exe")
        if _cached(previous):
            return previous
    return root / key / (NAME + ".exe")


def encoder_ready():
    if not platform_support.IS_WINDOWS:
        from vehicle_runtime.helper_status import capabilities
        return capabilities(encoder_path()) is not None
    try:
        return _cached(encoder_path())
    except (OSError, ValueError):
        return False


def image_only():
    """Identify the included image helper without launching a process from the UI."""
    try:
        p = encoder_path()
        return p.is_file() and p.stat().st_size == release.SIZE and digest(p) == release.SHA256
    except (OSError, ValueError):
        return False


def prepare_included():
    """Never download a compiler, run it from the checkout or start a tool installer."""
    if not platform_support.IS_WINDOWS:
        return None
    if encoder_ready():
        return encoder_path()
    src = ROOT / release.PACKAGE
    if not src.is_file() or build_id() != release.SOURCE_ID:
        return None  # Local source edit or developer-only checkout.
    if (src.resolve() != src or src.stat().st_nlink != 1 or src.stat().st_size != release.SIZE
            or digest(src) != release.SHA256):
        raise ValueError("The included encoder failed verification. Re-extract the original source ZIP.")
    return reuse_encoder(src, included=True)


def reuse_encoder(path, *, included=False):
    """Import a known build by content, without running anything in its source directory."""
    platform_support.require_windows_runner()
    from vehicle_runtime.helper_status import capabilities
    source = Path(path)
    dest = encoder_path()
    expected = LOCAL_BUILDS.get(dest.parent.name)
    if not expected or not source.is_file() or source.stat().st_size > 64*1024**2:
        raise ValueError("No matching verified build. Choose Set up vehicle compiler instead.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.parent.resolve() != dest.parent:
        raise ValueError("Choose a local compiler folder without links.")
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp)/dest.name
        shutil.copyfile(source, stage)
        if digest(stage) != expected or encoder_path() != dest:
            raise ValueError("This compiler does not match the source. Select another file or build locally.")
        info = capabilities(stage)
        if info is None or (included and not info.get("textureOnly")):
            raise ValueError("This compiler does not match the source. Select another file or build locally.")
        if encoder_ready():
            return dest
        receipt = stage.with_suffix(".json")
        record = dict(source=dest.parent.name, sha256=expected, target=TARGET)
        if included:
            record["origin"] = "included"
        receipt.write_text(json.dumps(record))
        stage.replace(dest)
        receipt.replace(dest.with_suffix(".json"))
    if not encoder_ready():
        raise ValueError("Could not verify the saved compiler. Try setup again.")
    return dest


def build_environment():
    env = dict(os.environ, RUSTUP_AUTO_INSTALL="0", CARGO_NET_GIT_FETCH_WITH_CLI="false",
               PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
    for key in ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
                "CARGO_TARGET_X86_64_PC_WINDOWS_MSVC_RUSTFLAGS", "CARGO_BUILD_TARGET", "RUSTC"):
        env.pop(key, None)
    cargo = Path(env.get("CARGO_HOME", Path.home()/".cargo")) / "bin"
    if cargo.is_dir():
        env["PATH"] = str(cargo) + os.pathsep + env.get("PATH", "")
    return env


def run(cmd, env, timeout=3600):
    p = subprocess.run(cmd, env=env, cwd=cache(), capture_output=True, timeout=timeout,
                       creationflags=HIDDEN, text=True, errors="replace")
    if p.returncode:
        raise ValueError(f"{Path(cmd[0]).name} could not finish. Check the setup details and retry.\n"
                         + (p.stdout + p.stderr)[-3500:])
    return p.stdout


def installer(name, progress):
    platform_support.require_windows_runner()
    url, pin = TOOLS[name]
    folder = cache()/"installers"
    folder.mkdir(exist_ok=True, parents=True)
    file = folder/name
    if file.resolve() != file or file.is_symlink() or file.is_junction():
        raise ValueError("Unexpected link in the installer cache.")
    if not file.is_file() or digest(file) != pin:
        progress("Downloading " + name + " from " + url.split("/")[2] + "…")
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            path = Path(temp)/name
            with urllib.request.urlopen(url, timeout=60) as r, path.open("xb") as out:
                if not r.url.startswith("https://"):
                    raise ValueError("Secure download unavailable.")
                while chunk := r.read(262144):
                    if out.tell()+len(chunk)>64*1024**2:
                        raise ValueError("Unexpected installer size.")
                    out.write(chunk)
            if digest(path) != pin:
                raise ValueError("The installer did not match the reviewed version. No installation started.")
            path.replace(file)
    if digest(file) != pin:
        raise ValueError("Installer verification failed.")
    return file


def setup_msvc(env, progress):
    platform_support.require_windows_runner()
    exe = installer("vs_BuildTools.exe", progress)
    progress("Review the Windows prompts. Close Microsoft setup once installation completes to continue.")
    # Only the verified Microsoft installer may elevate. Leave license acceptance to its UI.
    ps = Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    code = r"""
$env:PSModulePath=$PSHOME+'\Modules'; $ErrorActionPreference='Stop'
$exe=$env:VF_INSTALLER
$signature=Get-AuthenticodeSignature -LiteralPath $exe
if ($signature.Status -ne 'Valid' -or
    $signature.SignerCertificate.GetNameInfo('SimpleName',$false) -ne 'Microsoft Corporation' -or
    (Get-FileHash -LiteralPath $exe).Hash -ne $env:VF_DIGEST) {throw 'Microsoft signature or hash check failed'}
# The interactive installer rejects --norestart outside quiet/passive mode.
# Keep the interactive consent and restart choices visible.
$argsList=@('--wait','--add','Microsoft.VisualStudio.Component.VC.Tools.x86.x64',
            '--add','Microsoft.VisualStudio.Component.Windows11SDK.22621')
$result=Start-Process -FilePath $exe -ArgumentList $argsList -Verb RunAs -Wait -PassThru
if ($result.ExitCode -in 3010,1641) {throw 'Windows restart required. Save work and restart when ready.'}
if ($result.ExitCode -ne 0) {throw 'Build Tools installation cancelled or failed.'}
"""
    run([str(ps), "-NoProfile", "-NonInteractive", "-Command", code],
        dict(env, VF_INSTALLER=str(exe), VF_DIGEST=TOOLS[exe.name][1]), timeout=14400)


def rust_ready(env):
    for tool in ("rustc", "cargo"):
        path = shutil.which(tool, path=env["PATH"])
        if not path:
            return False
        try:
            version = run([path, "--version"], env, 15)
        except (ValueError, OSError, subprocess.SubprocessError):
            return False
        match = re.match(tool+r" (\d+)\.(\d+)\.", version)
        if not match or tuple(map(int,match.groups())) < tuple(map(int,RUST.split("."))):
            return False
    return True


def select_rust(env, install, progress):
    if rust_ready(env):
        return
    env["RUSTUP_TOOLCHAIN"] = CHANNEL
    if rust_ready(env) or not install:
        return
    progress("Preparing Rust and Cargo for Windows x64…")
    rustup = shutil.which("rustup", path=env["PATH"])
    if rustup:
        run([rustup, "toolchain", "install", CHANNEL, "--profile", "minimal", "--no-self-update"], env)
    else:
        exe = installer("rustup-init.exe", progress)
        run([str(exe), "-y", "--no-modify-path", "--profile", "minimal", "--default-toolchain", CHANNEL], env)
        env["PATH"] = build_environment()["PATH"]
    if not rust_ready(env):
        raise ValueError("Rust or Cargo is unavailable. Reopen Studio and retry.")


def prepare_encoder(*, workspace=None, install=False, progress=lambda message: None):
    if not platform_support.IS_WINDOWS:
        if encoder_ready():
            return encoder_path()
        raise ValueError("Build the host encoder using docs/LINUX.md before compiling.")
    from vehicle_runtime.helper_status import capabilities
    if encoder_ready():
        return encoder_path()
    env = build_environment()
    helper = encoder_path()
    helper.parent.mkdir(parents=True, exist_ok=True)
    if helper.parent.resolve() != helper.parent:
        raise ValueError("Choose an ordinary compiler folder without links.")
    select_rust(env, install, progress)
    if install and (rustup := shutil.which("rustup", path=env["PATH"])):
        if TARGET not in run([rustup, "target", "list", "--installed"], env).split():
            run([rustup, "target", "add", TARGET], env)
    progress("Checking Rust, the x64 linker and Windows SDK…")
    probe = [sys.executable, "-I", "-B", str(ROOT/"tools/build_preflight.py"), "encoder"]
    try:
        run(probe, env)
    except ValueError as exc:
        if not install or "BLOCKED | Rust target / MSVC linker / Windows SDK" not in str(exc):
            raise
        setup_msvc(env, progress)
        run(probe, env)
    target = cache()/"cargo"
    if target.resolve() != target:
        raise ValueError("The compiler build folder contains a link.")
    progress("Building the vehicle compiler. This can take several minutes…")
    args = [shutil.which("cargo", path=env["PATH"]), "build", "--release", "--locked", "--target", TARGET,
            "--manifest-path", str(SOURCE/"Cargo.toml"), "--target-dir", str(target), "--bin", NAME]
    try:
        run([*args, "--offline"], env)
    except ValueError as exc:
        if not any(term in str(exc).lower() for term in ("offline", "cached", "failed to download")):
            raise
        progress("Getting missing locked build inputs from crates.io and OpenRage…")
        if env.get("CARGO_NET_OFFLINE") == "true":
            raise
        run(args, env)
    with tempfile.TemporaryDirectory(dir=helper.parent) as temp:
        stage = Path(temp)/helper.name
        shutil.copyfile(target/TARGET/"release"/helper.name, stage)
        if capabilities(stage) is None or helper != encoder_path():
            raise ValueError("The new compiler could not be verified. Your projects are safe.")
        receipt = stage.with_suffix(".json")
        receipt.write_text(json.dumps(dict(source=helper.parent.name, sha256=digest(stage), target=TARGET)))
        stage.replace(helper)
        receipt.replace(helper.with_suffix(".json"))
    if not encoder_ready():
        raise ValueError("The compiler changed during verification. Retry setup.")
    return helper
