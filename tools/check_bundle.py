"""Verify the source archive and one pinned image encoder without executing any entry."""
from pathlib import Path, PurePosixPath
import stat
import hashlib
import sys

if __package__:
    from . import encoder_release as encoder
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import encoder_release as encoder
import zipfile

BANNED = set((".exe .dll .asi .zip .rar .whl .nupkg .msi .pdb .lib .pyc .pfx .pem .rpf .zft .zmt .pso "
              ".yft .ytd .ybn .vadd .so .7z .tar .gz .log .vhd .vhdx .obj .bin .cache .dxil .class "
              ".pyd .cab .msix .dylib .key .deb .appx .gltf .meta .bak").split())
REQUIRED = {encoder.PACKAGE,"tools/encoder_release.py","tools/build_texture_encoder.py",
            "compiler/prebuilt/NOTICES.md","compiler/prebuilt/LICENSES.txt",
            "compiler/texture_dictionary/src/bin/vehicle-texture-encoder.rs","studio/gta5_reader.py","studio/gta5_records.py","studio/reader_setup.py",
            "Start Vehicle Forge.cmd","tools/bootstrap.py","tools/setup_sources.py","studio/main.py",
            "LICENSE","THIRD_PARTY_NOTICES.md","tools/check_studio_env.py","studio/launch_site.py",
            "studio/system_page.py","compiler/texture_dictionary/Cargo.toml",
            *(f"studio/windows-runtime-py3{minor}.lock" for minor in range(12,16)),
            "vehicle_runtime/player.py","compiler/texture_dictionary/Cargo.lock","tools/gta5/Read.csproj",
            "tools/gta5/packages.lock.json","examples/kiri86/kiri86.vehicle","examples/kiri86/kiri86.glb"}


def check_source(path, header=None):
    if header is None:
        with path.open("rb") as f:
            header=f.read(96)
    if (path.suffix.lower() in BANNED or path.name.casefold() in
            {"1.0.2.1.json","natives.1.0.2.1.json","multi-host.json",".gitmodules"} or
            header.startswith((b"MZ",b"PK\x03\x04",b"\x7fELF",b"version https://git-lfs.github.com/spec/"))):
        raise ValueError(f"Unexpected binary, local input or LFS pointer in {path}")


def verify(archive):
    seen=set()
    sources={}
    with zipfile.ZipFile(archive) as z:
        for i in z.infolist():
            p=PurePosixPath(i.filename)
            if (not p.parts or p.parts[0]!="vehicle-forge-main" or ".." in p.parts
                    or "\\" in i.filename or ":" in i.filename or stat.S_ISLNK(i.external_attr >> 16)
                    or i.external_attr & 0x400 or i.flag_bits & 1 or i.orig_filename != i.filename
                    or any(s.casefold() in {".git", ".venv", "node_modules", "__pycache__", "gamedata",
                                             "target", "localrunnerapprovals", "dist", "build"} for s in p.parts)
                    or any(s.endswith((" ", ".")) for s in p.parts)):
                raise ValueError("Invalid source archive path")
            if i.is_dir():
                continue
            key="/".join(p.parts[1:]).casefold()
            if key.endswith((".glb", ".vehicle")) and not any(
                    key == base + ext for base in ("examples/kiri86/kiri86", "examples/kestrel/kestrel",
                                                    "tests/fixtures/panel_vehicle/panel_vehicle")
                    for ext in (".glb", ".vehicle")):
                raise ValueError(f"Unreviewed vehicle input {p}")
            if key in seen:
                raise ValueError(f"Duplicate path {p}")
            seen.add(key)
            relative = "/".join(p.parts[1:])
            if relative == encoder.PACKAGE:
                if (i.filename != "vehicle-forge-main/" + encoder.PACKAGE or
                        i.file_size != encoder.SIZE or
                        hashlib.sha256(z.read(i)).hexdigest() != encoder.SHA256):
                    raise ValueError("Unverified or misplaced vehicle encoder")
                continue
            with z.open(i) as f:
                check_source(p, f.read(96))
            prefix = "compiler/texture_dictionary/"
            if relative.startswith(prefix):
                item = relative[len(prefix):]
                if item in ("Cargo.toml", "Cargo.lock") or item.startswith("src/"):
                    if i.file_size > 4 * 1024**2:
                        raise ValueError("Unexpected encoder input size")
                    sources[item] = hashlib.sha256(z.read(i)).hexdigest()
        if encoder.source_id(sources) != encoder.SOURCE_ID:
            raise ValueError("Vehicle encoder does not match the archived Rust sources")
        if not {n.casefold() for n in REQUIRED} <= seen or z.testzip():
            raise ValueError("Incomplete source archive")
    return len(seen)


if __name__=="__main__":
    print(verify(sys.argv[1]), "source files")
