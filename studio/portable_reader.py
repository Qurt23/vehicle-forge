"""On-demand, application-local .NET runtime for separately authorized readers."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import urllib.request
from zipfile import ZipFile

from vehicle_runtime.portable import catalog, copy_checked, inventory
from vehicle_runtime.runner_dependencies import ordinary_file

READER_FILES = {"Read.dll", "Read.runtimeconfig.json", "Read.deps.json",
                "CodeWalker.Core.dll", "SharpDX.dll", "SharpDX.Mathematics.dll",
                "ShadersGen9Conversion.xml", "strings.txt"}
VERSION = "8.0.34"
ARCHIVE = f"dotnet-runtime-{VERSION}-win-x64.zip"
URL = f"https://builds.dotnet.microsoft.com/dotnet/Runtime/{VERSION}/{ARCHIVE}"
SHA512 = "d86d165a29dcdb71df23dd150a3fc5db6386fa55da5cb18c0c22889a0dab5071a3a2d852572e6cebfecf12b489870ac76243ae35665a746ed5b1011e7c68979d"
MAX_BYTES = 48 * 1024 * 1024


def base():
    from project import HOME
    return HOME / "OptionalRuntime"


def check_directory(path):
    if path.resolve() != path or any(p.is_symlink() or p.is_junction() for p in (path, *path.parents)):
        raise ValueError("Choose an ordinary local folder for optional dependencies.")


def reader_path(pins):
    if not pins or set(pins) != READER_FILES:
        raise ValueError("This distribution has no approved GTA V reader. GLB and glTF remain available.")
    key = hashlib.sha256(json.dumps(pins, sort_keys=True).encode()).hexdigest()[:24]
    return base() / key


def reader_ready(folder, pins):
    check_directory(folder)
    if not folder.exists():
        return False
    if {p.name for p in folder.iterdir()} != READER_FILES or inventory(folder, READER_FILES) != pins:
        raise ValueError("The installed GTA V reader changed. Restore the matching trusted reader before retrying.")
    return True


def find_runtime():
    system = Path(os.environ.get("ProgramW6432", os.environ.get("ProgramFiles", ""))) / "dotnet"
    for folder in (system, base() / VERSION):
        exe = folder / "dotnet.exe"
        if not folder.is_absolute() or not ordinary_file(exe):
            continue
        if folder != system:
            expected = catalog()["dotnet"]
            actual = {f.relative_to(folder).as_posix() for f in folder.rglob("*") if f.is_file()}
            if set(expected) != actual or inventory(folder, expected) != expected:
                raise ValueError("The local .NET runtime changed. Restore the matching runtime before retrying.")
        versions = folder / "shared/Microsoft.NETCore.App"
        for version in versions.glob("8.0.*"):
            if (version.name[4:].isdigit() and ordinary_file(version / "coreclr.dll")
                    and ordinary_file(folder / "host/fxr" / version.name / "hostfxr.dll")):
                return exe
    return None


def unpack_runtime(archive, target, expected):
    check_directory(target)
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha512").hexdigest() != SHA512:
            raise ValueError("Unexpected Microsoft runtime archive. Obtain the matching x64 ZIP and retry.")
        stream.seek(0)
        with ZipFile(stream) as z, tempfile.TemporaryDirectory(dir=target.parent) as temp:
            if set(z.namelist()) != set(expected):
                raise ValueError("Unexpected .NET runtime inventory.")
            stage = Path(temp) / "runtime"
            z.extractall(stage)
            if inventory(stage, expected) != expected:
                raise ValueError("Incomplete .NET runtime. Check free disk space and retry.")
            stage.rename(target)


def prepare(pins, source, offline):
    target = reader_path(pins)
    check_directory(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not reader_ready(target, pins):
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            stage = Path(tmp) / "reader"
            copy_checked(source, stage, pins)
            stage.rename(target)
    if find_runtime() is None:
        with tempfile.TemporaryDirectory(dir=base()) as tmp:
            archive = offline
            if archive is None:
                archive = Path(tmp) / ARCHIVE
                with urllib.request.urlopen(URL, timeout=60) as response, archive.open("xb") as file:
                    if not response.url.startswith("https://"):
                        raise ValueError("Unexpected runtime download location.")
                    while block := response.read(1024 * 1024):
                        if file.tell() + len(block) > MAX_BYTES:
                            raise ValueError("Unexpected runtime download size.")
                        file.write(block)
            unpack_runtime(archive, base() / VERSION, catalog()["dotnet"])
    command()


def command():
    pins = catalog().get("reader")
    folder = reader_path(pins)
    if reader_ready(folder, pins) and (runtime := find_runtime()):
        return [str(runtime), str(folder / "Read.dll")]
    raise ValueError("Choose an authorized reader and prepare the .NET 8 runtime in Studio.")


def ensure(ui):
    from activity import read_task
    from PySide6.QtWidgets import QFileDialog, QMessageBox
    pins = catalog().get("reader")
    folder = reader_path(pins)
    source = None
    if not read_task(ui, "Checking the GTA V reader…", lambda: reader_ready(folder, pins)):
        if QMessageBox.question(ui, "Optional GTA V reader",
                "Choose a separately authorized reader folder? Studio copies only the verified reader files "
                "into your Windows account. GLB and glTF work without this reader.",
                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes:
            return False
        choice = QFileDialog.getExistingDirectory(ui, "Select the authorized GTA V reader folder")
        if not choice:
            return False
        source = Path(choice)
    offline = None
    if not read_task(ui, "Checking for the .NET runtime…", find_runtime):
        if source and ordinary_file(source / ARCHIVE):
            offline = source / ARCHIVE
        action = ("Use the matching Microsoft archive from the selected folder" if offline else
                  "Download the Microsoft .NET 8 x64 runtime (32 MiB)")
        if QMessageBox.question(ui, "Missing .NET 8 runtime",
                action + "? Studio verifies its checksum and extracts it for this account only. No SDK or "
                "administrator access is required.", QMessageBox.Yes | QMessageBox.Cancel,
                QMessageBox.Cancel) != QMessageBox.Yes:
            return False
    elif source is None:
        return True
    read_task(ui, "Verifying and preparing the optional GTA V reader…", lambda: prepare(pins, source, offline))
    return True
