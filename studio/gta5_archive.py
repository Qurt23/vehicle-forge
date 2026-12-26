"""Read local mod containers. Never extract archive paths to the filesystem."""
from pathlib import Path, PurePosixPath
import io
import os
import struct
import subprocess
import tempfile
import zipfile
import zlib

LIMIT = 512 << 20
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)
KINDS = {".rpf", ".yft", ".ytd", ".meta", ".rar", ".zip"}


def safe(name):
    name = name.replace("\\", "/")
    if name.startswith(("/", "-")) or ":" in name or ".." in name.split("/") or "\0" in name:
        raise ValueError(f"Unsafe archive path: {name!r}")
    return str(PurePosixPath(name))


def rar(path, name=None):
    unavailable = "RAR support unavailable. Extract the mod and select its folder."
    if os.name == "nt":
        import ctypes
        directory = ctypes.create_unicode_buffer(32768)
        if not 0 < ctypes.windll.kernel32.GetSystemDirectoryW(directory, len(directory)) < len(directory):
            raise ValueError(unavailable)
        tar = Path(directory.value)/"tar.exe"
    else:
        tar = Path("/usr/bin/tar")
    if not tar.is_absolute() or not tar.is_file():
        raise ValueError(unavailable)
    # Windows tar can lose Unicode paths in argv. Pass the file handle and
    # keep the child in its system directory, never in the mod workspace.
    cmd = [str(tar), "-tf" if name is None else "-xOf", "-"]
    if name is not None:
        if any(c in name for c in "*?"):
            raise ValueError("Wildcard in RAR member name")
        # bsdtar matches glob patterns even with shell=False. Match
        # brackets literally in author names and edition labels.
        cmd += ["--", name.replace("[","[[]")]
    with path.open("rb") as archive, subprocess.Popen(
            cmd, cwd=tar.parent, stdin=archive, stdout=subprocess.PIPE, creationflags=FLAGS) as proc:
        data = proc.stdout.read((LIMIT if name else 4 << 20) + 1)
        if len(data) > (LIMIT if name else 4 << 20):
            proc.kill()
            raise ValueError("RAR exceeds import limits")
        if proc.wait():
            raise ValueError("Cannot read RAR. Extract the mod locally and select its folder.")
        return data


def rpf(data):
    if len(data)<16:
        raise ValueError("Incomplete RPF header. Select the complete mod archive.")
    magic, count, size, mode = struct.unpack_from("<4sII4s", data)
    if magic != b"7FPR" or mode not in (b"OPEN", bytes(4)):
        raise ValueError("Expected a readable OPEN GTA V RPF7 mod archive")
    start = 16 + 16 * count
    if count > 100000 or start + size > len(data):
        raise ValueError("Invalid RPF directory")
    names = data[start:start+size]
    seen = set()

    def visit(i, prefix):
        if i >= count or i in seen or prefix.count("/") > 64:
            raise ValueError("Invalid RPF tree")
        seen.add(i)
        at = 16 + i * 16
        offset, flags, a, b = struct.unpack_from("<4I", data, at)
        name_at = offset & 65535
        end_name = names.find(b"\0", name_at)
        if end_name < 0:
            raise ValueError("Invalid RPF member name. Check the directory table.")
        name = safe(names[name_at:end_name].decode("utf8"))
        path = prefix + name
        if flags == 0x7fffff00:
            for j in range(a, a+b):
                yield from visit(j, path + "/" if i else "")
            return
        if Path(path).suffix.lower() not in KINDS:
            return
        length = int.from_bytes(data[at+2:at+5], "little")
        pos = ((flags >> 8) & 0x7fffff) * 512
        resource = flags >> 31
        if resource and pos+16 > len(data):
            raise ValueError(f"Incomplete resource header: {path}")
        if resource and length == 0xffffff:
            length = int.from_bytes(bytes(data[pos+x] for x in (7,14,5,2)), "little")
        end = pos + (length or a)
        if end > len(data) or pos < start + size or end-pos > LIMIT or (resource and end-pos < 16):
            raise ValueError(f"Invalid RPF member: {path}")
        payload = data[pos:end]
        if resource:
            version = (a >> 28) * 16 + (b >> 28)
            payload = struct.pack("<4sIII", b"RSC7", version, a, b) + payload[16:]
        elif b:
            raise ValueError(f"Protected entry requires a readable mod export: {path}")
        elif length:
            dec = zlib.decompressobj(-15)
            payload = dec.decompress(payload, min(a,LIMIT)+1)
            if not dec.eof or len(payload) != a or a > LIMIT:
                raise ValueError(f"Invalid compressed entry: {path}")
        yield path, payload

    yield from visit(0, "")


def discover(source):
    files = {}
    remaining = 2 << 30

    def add(name, data, depth=0):
        nonlocal remaining
        remaining -= len(data)
        if remaining < 0 or len(data) > LIMIT or depth > 8:
            raise ValueError("Mod exceeds import limits. Select a single DLC.")
        suffix = Path(name).suffix.lower()
        prefix = name + "/"
        if suffix == ".rpf":
            try:
                for entry, payload in rpf(data):
                    add(prefix+entry, payload, depth+1)
            except (ValueError,zlib.error) as exc:
                raise ValueError(f"Check {name}. {exc}") from exc
        elif suffix == ".zip":
            try:
                with zipfile.ZipFile(io.BytesIO(data)) as archive:
                    for item in archive.infolist():
                        if Path(item.filename).suffix.lower() in KINDS:
                            if item.file_size > min(remaining,LIMIT):
                                raise ValueError(f"ZIP entry too large: {item.filename}")
                            if item.flag_bits & 1:
                                raise ValueError(f"Supply a readable local export for {item.filename}.")
                            add(prefix+safe(item.filename), archive.read(item), depth+1)
            except (zipfile.BadZipFile,EOFError,NotImplementedError,zlib.error) as exc:
                raise ValueError(f"Cannot read {name}. Check the ZIP or select its extracted folder.") from exc
        elif suffix == ".rar":
            from project import HOME, workspace_paths
            jobs = workspace_paths.root(HOME)/"Jobs"
            jobs.mkdir(exist_ok=True)
            with tempfile.TemporaryDirectory(dir=jobs) as folder:
                path = Path(folder)/"input.rar"
                path.write_bytes(data)
                for entry in rar(path).decode("utf8").splitlines():
                    if Path(entry).suffix.lower() in KINDS:
                        add(prefix+safe(entry), rar(path, entry), depth+1)
        else:
            if name.lower() in files:
                raise ValueError("Duplicate resource: "+name)
            files[name.lower()] = data

    source = Path(source).resolve(strict=True)
    for path in source.rglob("*") if source.is_dir() else [source]:
        if path.suffix.lower() not in KINDS or not path.is_file():
            continue
        if not path.resolve().is_relative_to(source) or path.stat().st_size > LIMIT:
            raise ValueError("External or oversized input: "+path.name)
        add(path.relative_to(source).as_posix() if source.is_dir() else path.name, path.read_bytes())
    return files
