"""Build a local Windows x64 acceptance ZIP from one committed tree and pinned inputs.

No publication step. Private runner and reader files stay outside this ZIP.
"""
import argparse
from hashlib import sha256, sha512
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "studio")]
from vehicle_runtime.helper_status import capabilities
from vehicle_runtime.portable import check_pack
from vehicle_runtime.runner_dependencies import digest
from portable_reader import ARCHIVE, READER_FILES, SHA512

EMBED = "python-3.12.10-embed-amd64.zip"
PSF = "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3"
HELPER = "vehicle-texture-dictionary.exe"
BASE = {"LICENSE", "THIRD_PARTY_NOTICES.md", "CREDITS.md", "AUTHORS.md", "compatibility.json",
        "docs/QUICK_START.md", "docs/PORTABLE.md", "compiler/OpenRage-LICENSE.txt",
        "compiler/streams.json", "compiler/catalog-prefix.json", "vehicle_runtime/runner-dependencies.json",
        "vehicle_runtime/runner-revisions.json", "examples/kiri86/kiri86.glb", "examples/kiri86/README.md",
        "examples/kiri86/kiri86.vehicle", "tools/runner-patches/LICENSE"}
QT = {"QtCore", "QtGui", "QtWidgets", "QtOpenGL", "QtOpenGLWidgets", "QtNetwork", "QtSvg"}
PLUGINS = {"platforms/qwindows.dll", "platforms/qoffscreen.dll", "styles/qmodernwindowsstyle.dll",
           "imageformats/qjpeg.dll", "imageformats/qico.dll", "imageformats/qgif.dll",
           "imageformats/qsvg.dll", "iconengines/qsvgicon.dll"}


def source_file(name):
    p = PurePosixPath(name)
    if name in BASE:
        return True
    if p.parent.as_posix() == "assets/branding":
        return p.name in {"app.ico", "symbol.png", "welcome.png", "splash.png", "wordmark-dark.png"}
    if p.parent.as_posix() == "tools":
        return p.name in {"runner_architecture.py", "runner_dependencies.py", "managed_git.py", "setup_sources.py"}
    return (p.suffix == ".py" and p.parent.as_posix() in {"compiler", "studio", "vehicle_runtime", "research"}
            and not p.name.startswith("test_"))


def wheel_file(name):
    p = PurePosixPath(name)
    if p.parts[0].endswith(".dist-info"):
        return p.name in {"METADATA", "WHEEL"} or "license" in name.lower() or "copying" in name.lower()
    if name.startswith("PySide6/"):
        if name.startswith("PySide6/plugins/"):
            return name[len("PySide6/plugins/"):] in PLUGINS
        if p.suffix == ".py":
            return len(p.parts) == 2 or name.startswith("PySide6/support/")
        if len(p.parts) != 2:
            return False
        return (p.name in {"opengl32sw.dll", "pyside6.abi3.dll", "msvcp140.dll", "concrt140.dll",
                           "msvcp140_1.dll", "msvcp140_2.dll", "vcruntime140.dll", "vcruntime140_1.dll"}
                or p.name in {m + ".pyd" for m in QT}
                or p.name in {"Qt6" + m[2:] + ".dll" for m in QT})
    return (not {"tests", "test", "examples"}.intersection(p.parts)
            and p.suffix.lower() not in {".exe", ".lib", ".h", ".hpp", ".pdb", ".pyi", ".pyc", ".bat", ".cmd"})


def extract(z, dst, include):
    for item in z.infolist():
        name = item.filename
        if item.is_dir() or not include(name):
            continue
        path = dst / name
        if ("\\" in item.orig_filename or ":" in name or ".." in PurePosixPath(name).parts
                or not path.resolve().is_relative_to(dst.resolve())):
            raise ValueError(f"Unexpected package path: {name}")
        path.parent.mkdir(parents=True, exist_ok=True)
        with z.open(item) as src, path.open("xb") as out:
            shutil.copyfileobj(src, out)


def add_python(runtime, inputs, wheels, lock):
    python = inputs / EMBED
    if digest(python) != PSF:
        raise ValueError("Unexpected Python embeddable distribution")
    with ZipFile(python) as z:
        extract(z, runtime, lambda name: name != "python312._pth")
    (runtime / "python312._pth").write_text(
        "python312.zip\n.\npackages\n../app/studio\n../app\n../app/compiler\n../app/research\n",
        encoding="ascii")
    hashes = {digest(p): p for p in wheels.glob("*.whl")}
    for line in lock.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        pin = re.fullmatch(r"([\w.-]+)==([\w.]+) --hash=sha256:([a-f0-9]{64})", line)
        if not pin or pin[3] not in hashes:
            raise ValueError("Missing or changed locked runtime wheel: " + line.split()[0])
        with ZipFile(hashes[pin[3]]) as z:
            extract(z, runtime / "packages", wheel_file)


def load_pins(args):
    data = {"schema": 1, "runners": {}}
    if not args.local_pins:
        return data
    if not args.pins_sha256 or digest(args.local_pins) != args.pins_sha256:
        raise ValueError("Review and pin the local input catalog before packaging")
    pins = json.loads(args.local_pins.read_text(encoding="utf-8"))
    for name, pack in pins.get("runners", {}).items():
        if set(pack) != {"revision", "files", "overlay"}:
            raise ValueError("Only runtime fingerprints may enter the catalog")
        check_pack(name, pack)
        if type(pack["overlay"]) is not bool or not all(re.fullmatch("[0-9a-f]{64}", v) for v in pack["files"].values()):
            raise ValueError("Invalid runtime fingerprints")
        data["runners"][name] = pack
    if "reader" in pins:
        files = pins["reader"]
        if set(files) != READER_FILES or not all(re.fullmatch("[0-9a-f]{64}", v) for v in files.values()):
            raise ValueError("Invalid reader fingerprints")
        runtime = (args.inputs / ARCHIVE).read_bytes()
        if sha512(runtime).hexdigest() != SHA512:
            raise ValueError("Unexpected Microsoft archive")
        with ZipFile(io.BytesIO(runtime)) as z:
            data["dotnet"] = {n: sha256(z.read(n)).hexdigest() for n in z.namelist() if not n.endswith("/")}
        data["reader"] = files
    return data


def make_launcher(folder, template):
    files = sorted(p for p in folder.rglob("*") if p.is_file())
    manifest = folder / "files.sha256"
    manifest.write_text("".join(f"{digest(p)}  {p.relative_to(folder).as_posix()}\n" for p in files), encoding="utf-8")
    src = folder.parent / "VehicleForge.cs"
    src.write_text(template.replace("MANIFEST_DIGEST", digest(manifest)), encoding="utf-8-sig")
    compiler = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    subprocess.run([compiler, "/nologo", "/target:winexe", "/platform:x64", "/optimize+",
                    "/reference:System.Windows.Forms.dll", "/win32icon:" + str(folder / "app/assets/branding/app.ico"),
                    "/out:" + str(folder / "VehicleForge.exe"), src], check=True)


def build(args):
    helper = args.inputs / "Cargo/release" / HELPER
    if digest(helper) != args.encoder_sha256:
        raise ValueError("Recheck the separately built Rust encoder")
    data = load_pins(args)
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    with tempfile.TemporaryDirectory(dir=args.output.parent) as temp:
        folder = Path(temp) / "VehicleForge"
        app = folder / "app"
        source = folder.parent / "tracked.zip"
        subprocess.run(["git", "archive", "--format=zip", "-o", source, revision], cwd=ROOT, check=True)
        with ZipFile(source) as z:
            extract(z, app, source_file)
            lock = z.read("studio/windows-runtime-py312.lock").decode()
            template = z.read("tools/Portable.cs").decode()
        data.update(revision=revision, encoder=args.encoder_sha256)
        (app / "portable.json").write_text(json.dumps(data, sort_keys=True, indent=2), encoding="utf8")
        add_python(folder / "runtime", args.inputs, args.wheels, lock)
        binary = app / "tools" / HELPER
        shutil.copyfile(helper, binary)
        if digest(binary) != args.encoder_sha256 or capabilities(binary) is None:
            raise ValueError("Bundled Rust encoder failed its capability check")
        make_launcher(folder, template)
        archive = folder.parent / "candidate.zip"
        with ZipFile(archive, "x", ZIP_DEFLATED, compresslevel=6) as z:
            for path in sorted(folder.rglob("*")):
                if path.is_file():
                    z.write(path, path.relative_to(folder))
        with ZipFile(archive) as z:
            if z.testzip() or not {"VehicleForge.exe", "app/tools/" + HELPER} <= set(z.namelist()):
                raise ValueError("Incomplete portable archive")
            print("Local only", revision, len(z.namelist()), archive.stat().st_size, digest(archive))
        if args.output.exists():
            raise FileExistsError(args.output)
        archive.rename(args.output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("inputs", "wheels", "output"):
        parser.add_argument("--" + key, required=True, type=Path)
    parser.add_argument("--encoder-sha256", required=True)
    parser.add_argument("--local-pins", type=Path)
    parser.add_argument("--pins-sha256")
    build(parser.parse_args())
