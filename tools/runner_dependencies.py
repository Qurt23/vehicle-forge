"""Stage the selected upstream runner's runtime outputs without bundling binaries."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile

from vehicle_runtime.runner_dependencies import (
    MANIFEST, digest, ordinary_file, requirements, runtime_errors, shader_valid,
)


# Verified NuGet archive shared by the currently supported runner revisions.
# Keep the publisher, package, per-file and Authenticode checks independent.
AGILITY_ARCHIVES = {
    "1.620.2": "70489669c2bbeaf318b62d72b0ac3e753d521387bfc848c9763791c4e920bfcc",
}


def selected_spec(source, runner, revision):
    spec = requirements(runner, revision)
    if spec is None:
        return None
    # Derive the regular replacement inventory from the selected build inputs.
    extensions = {".hlsl", ".views", ".interface", ".cbvs", ".srvs", ".tsrvs", ".tuavs"}
    names = {p.with_suffix(".dxil").name if p.suffix == ".hlsl" else p.name
             for p in (source / "shaders/replace").iterdir()
             if p.is_file() and p.suffix in extensions}
    if runner.startswith("pascalvodka-"):
        # Pascal's build.rs also emits the alternate ray-miss form for
        # shaders declaring LARP_RT_MISS directly or via a sibling include.
        folder = source / "shaders/replace"
        for shader in folder.glob("*.hlsl"):
            text = shader.read_text(encoding="utf-8")
            includes = re.findall(r'^\s*#include\s*"([^"/\\]+)"', text, re.M)
            if "LARP_RT_MISS" in text or any(
                    ordinary_file(folder / inc) and "LARP_RT_MISS" in
                    (folder / inc).read_text(encoding="utf-8") for inc in includes):
                names.add(shader.with_suffix(".miss.dxil").name)
    expected = set(spec["shaderFiles"])
    if names != {name for name in expected if "/" not in name}:
        raise ValueError("Shader sources differ from the selected runner runtime profile")
    # These are the exports and publisher pins used by this exact runner revision.
    agility = (source / "apps/larp/src/agility.rs").read_text(encoding="utf-8")
    match = re.search(r"D3D12SDKVersion:\s*(?:u32\s*=\s*|AtomicU32\s*=\s*AtomicU32::new\()(\d+)", agility)
    installer = source / "scripts/get-runtimes.ps1"
    if not match or int(match[1]) != spec["agilityExport"]:
        raise ValueError("Runner Agility export differs from the selected runtime profile")
    if runner.startswith("lmb-"):
        # No downloader in LMB. Require the same pinned Agility files at staging.
        return spec
    script = installer.read_text(encoding="utf-8-sig")
    if (f"microsoft.direct3d.d3d12/{spec['agilityPackage']}/" not in script
            or AGILITY_ARCHIVES.get(spec["agilityPackage"], "unlisted").upper() not in script.upper()
            or any(checksum.upper() not in script.upper() for checksum in spec["agilityFiles"].values())):
        raise ValueError("Upstream Agility installer differs from the selected runtime profile")
    # Do not execute a modified downloader when repairing an existing build.
    from tools.managed_git import managed_environment
    original = subprocess.check_output(
        ["git", "-C", str(source), "show", f"{revision}:scripts/get-runtimes.ps1"],
        env=managed_environment((source,)))
    if installer.read_bytes().replace(b"\r\n", b"\n") != original.replace(b"\r\n", b"\n"):
        raise ValueError("Restore the upstream runtime downloader at the selected revision")
    return spec


def require_shader_source(candidates, source, spec):
    for candidate in candidates:
        if all(shader_valid(candidate / name) for name in spec["shaderFiles"]):
            # Binding sidecars are copied verbatim by the upstream shader build.
            if all(digest(candidate / name) == digest(source / "shaders/replace" / name)
                   for name in spec["shaderFiles"] if not name.endswith(".dxil")):
                return candidate
    raise ValueError("Missing or incomplete Cargo shader-replace output. "
                     "Re-run the selected runner Cargo release build with DXC available "
                     "and keep the same CARGO_TARGET_DIR (see docs/BUILD.md).")


def prepare_agility(folder, candidates, source, spec):
    folder.mkdir()
    for name, checksum in spec["agilityFiles"].items():
        for candidate in candidates:
            path = candidate / name
            if ordinary_file(path) and digest(path) == checksum:
                shutil.copyfile(path, folder / name)
                break
    if not all(ordinary_file(folder / name) and digest(folder / name) == checksum
               for name, checksum in spec["agilityFiles"].items()):
        # Default Windows execution policies can disallow downloaded .ps1 files.
        # Read only the pinned D3D12 members, including the required licences.
        version = spec["agilityPackage"]
        checksum = AGILITY_ARCHIVES.get(version)
        if not checksum:
            raise ValueError("Unverified Microsoft Agility package version")
        package = "microsoft.direct3d.d3d12"
        url = f"https://api.nuget.org/v3-flatcontainer/{package}/{version}/{package}.{version}.nupkg"
        with tempfile.TemporaryDirectory() as work:
            archive = Path(work) / "runtime.zip"
            with urllib.request.urlopen(url, timeout=60) as response, archive.open("xb") as out:
                shutil.copyfileobj(response, out)
            if digest(archive) != checksum:
                raise ValueError("Unverified Microsoft Agility package")
            with zipfile.ZipFile(archive) as sdk:
                for name, expected in spec["agilityFiles"].items():
                    target = folder / name
                    if not target.exists():
                        member = "build/native/bin/x64/" + name if name.endswith(".dll") else name
                        with sdk.open(member) as src, target.open("xb") as dst:
                            shutil.copyfileobj(src, dst)
                    if not ordinary_file(target) or digest(target) != expected:
                        raise ValueError(f"Unverified Agility SDK file: D3D12/{name}")
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                        "$s = Get-AuthenticodeSignature -LiteralPath './D3D12Core.dll'; "
                        "if ($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject "
                        "-notmatch '^CN=Microsoft Corporation(,|$)') {exit 1}"],
                       cwd=folder, check=True, timeout=90)
    for name, checksum in spec["agilityFiles"].items():
        if not ordinary_file(folder / name) or digest(folder / name) != checksum:
            raise ValueError(f"Unverified Agility SDK file: D3D12/{name}")


def stage_runtime(destination, source, exe, runner, revision, upstream=None, runtime_source=None):
    spec = selected_spec(source, runner, revision)
    if spec is None:
        return
    shader_source = require_shader_source(
        (source / "target/shader-replace", exe.parent / "shader-replace",
         source.parent / "target/shader-replace"), source, spec)
    # First prepare a complete verified set. Never replace a user's conflicting
    # runtime files or an existing custom shader pack implicitly.
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        stage = Path(temp)
        for name in spec["shaderFiles"]:
            target = stage / "shader-replace" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(shader_source / name, target)
            if digest(target) != digest(shader_source / name):
                raise ValueError(f"Shader changed during staging: {name}")
        candidates = [destination / "D3D12", exe.parent / "D3D12", source / "D3D12"]
        if upstream is not None:
            candidates.append(upstream / "D3D12")
        if runtime_source is not None:
            candidates.insert(0, runtime_source / "D3D12")
        prepare_agility(stage / "D3D12", candidates, source, spec)
        manifest = {"schema": 1, "revision": revision,
                    "agilityPackage": spec["agilityPackage"],
                    "shaderSha256": {name: digest(stage / "shader-replace" / name)
                                     for name in spec["shaderFiles"]}}
        (stage / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        files = sorted(p.relative_to(stage) for p in stage.rglob("*") if p.is_file())
        # Check all conflicts before copying any file. Repeated setup copies only
        # absent files and keeps the existing pairing, saves and optional files.
        for name in files:
            target = destination / name
            if (target.exists() or target.is_symlink()) and (
                    not ordinary_file(target) or digest(target) != digest(stage / name)):
                raise ValueError(f"Conflicting runner dependency: {name}. "
                                 "Move the conflicting file aside and rerun --repair-runtime.")
            for parent in target.parents:
                if parent == destination.parent:
                    break
                if parent.exists() and (parent.is_symlink() or parent.resolve() != parent.absolute()):
                    raise ValueError(f"Linked runner dependency directory: {name}")
        added = []
        try:
            for name in files:
                target = destination / name
                if target.exists():
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                # Same volume and no overwrite of an existing destination.
                (stage / name).rename(target)
                added.append(target)
            errors = runtime_errors(destination, spec, revision)
            if errors:
                raise ValueError(f"Runner dependency readback failed: {', '.join(errors[:4])}")
        except BaseException:
            for target in reversed(added):
                target.unlink()
            raise
    print(f"Verified runner resources: {len(spec['shaderFiles'])} shader files, "
          f"Agility SDK {spec['agilityPackage']}.")
