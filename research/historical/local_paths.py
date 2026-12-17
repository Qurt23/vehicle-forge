"""Local inputs for the historical experiments. No production settings are read."""
import os
from pathlib import Path
import stat


SDK = Path(__file__).resolve().parents[2]
ROOT = Path(os.environ.get("VEHICLE_FORGE_RESEARCH_ROOT", SDK.parent / "forge-research-local")).absolute()
BIN = ROOT / "runner" / "bin"
GAME = ROOT / "game"
PRIVATE = ROOT / "references"
EVIDENCE = ROOT / "evidence"
INDEX = ROOT / "index"
ROUNDTRIP = ROOT / "roundtrip"
CDB = os.environ.get("VEHICLE_FORGE_RESEARCH_CDB", "cdb.exe")
FFMPEG = os.environ.get("VEHICLE_FORGE_RESEARCH_FFMPEG", "ffmpeg.exe")
SIXNG = os.environ.get("VEHICLE_FORGE_RESEARCH_SIXNG", "sixng.exe")
PROCEDURAL = Path(os.environ.get("VEHICLE_FORGE_RESEARCH_PROCEDURAL", PRIVATE / "sdk_test_vehicle_001.glb"))
TRACE_RUNNER = Path(os.environ.get("VEHICLE_FORGE_RESEARCH_TRACE_RUNNER", ROOT / "tools" / "larp.exe"))
TRIAL_MENU = ROOT / "tools" / "vise-menu.asi"
TRIAL_VFS = ROOT / "tools" / "vise-vfs.asi"
TRIAL_RUNTIME = ROOT / "tools" / "vehicle_runtime.asi"


def ordinary(path):
    resolved = path.resolve(strict=True)
    if resolved != path.absolute():
        raise ValueError(f"Trial path must not use links: {path.name}")
    for item in (path, *path.parents):
        info = item.lstat()
        if stat.S_ISLNK(info.st_mode) or (
            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise ValueError(f"Trial path must not use links: {path.name}")
    if path.is_file() and path.stat().st_nlink != 1:
        raise ValueError(f"Trial file must not be a hard link: {path.name}")
    return resolved


def isolated_archive():
    original = os.environ.get("VEHICLE_FORGE_RESEARCH_STOCK_PACKS")
    if not original:
        raise ValueError("Set VEHICLE_FORGE_RESEARCH_STOCK_PACKS to an authorized original packs.rpf")
    source = Path(original).resolve(strict=True)
    target = ordinary(GAME / "packs.rpf")
    if (source.name.lower() != "packs.rpf" or source.is_relative_to(ROOT)
            or target.samefile(source) or target.stat().st_size != source.stat().st_size):
        raise ValueError("A separate writable copy of the matching archive is required")
    return source, target


def require_isolated():
    if not os.environ.get("VEHICLE_FORGE_RESEARCH_ROOT"):
        raise ValueError("Set VEHICLE_FORGE_RESEARCH_ROOT to a dedicated scratch runner and game copy")
    root = ordinary(ROOT)
    if root.is_relative_to(SDK) or SDK.is_relative_to(root):
        raise ValueError("Keep the research root separate from the source checkout")
    for path in (BIN, GAME, PRIVATE, EVIDENCE, BIN / "mods" / "stream", BIN / "launch.ps1",
                 BIN / "larp.exe", BIN.parent / "game-dir.txt", GAME / "packs.rpf"):
        ordinary(path)
    for name in ("vise-menu.asi", "vise-vfs.asi", "vehicle_runtime.asi"):
        path = BIN / "plugins" / name
        if path.exists() or path.is_symlink():
            ordinary(path)
    selected = Path((BIN.parent / "game-dir.txt").read_text(encoding="utf-8-sig").strip())
    if not selected.is_absolute() or selected.resolve(strict=True) != GAME:
        raise ValueError("The scratch launcher must point to the scratch game directory")
