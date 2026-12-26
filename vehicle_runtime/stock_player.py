"""Version-pinned local copies for the ordinary VISE VFS transport.

A separate user decision is bound to the exact path and local runtime set.
The original binary continues to have startup ABI 0.
"""
import hashlib
import json
from pathlib import Path
import tempfile

from . import player
from .local_pairing import RUNNER_PROFILES, UPSTREAM_097, approval_path
from .compatibility import BUILD
from .package_storage import scan, copy_verified
from .runner_dependencies import requirements

SCOPE = "original-vfs-097"
LAYERED_SCOPE = "original-vfs-0910"
# Both verified runners crashed during Game Init after registering all streams.
# Keep isolated preparation available without treating it as a playable profile.
LAYERED_NOTICE = ("Play is blocked because VISE 0.9.10 crashed during game startup. "
                  "You can prepare packages here. For Play, use a separate VISE 0.9.7 "
                  "profile with readable original startup data or an authorized export.")
UPSTREAM_0910 = player.UPSTREAM_0910
_LMB_FILES = ("msvcp140.dll", "SDL3.dll", "vcruntime140.dll", "vcruntime140_1.dll")
_LMB_DIRS = ("dlss", "fsr", "legal", "presets", "streamline", "xess")


def _runtime(executable, target):
    root = executable.parent
    files = {executable.name: executable}
    folders = ["shader-replace"]
    if target.startswith("lmb-"):
        folders.extend(_LMB_DIRS)
        files.update({k: root / k for k in _LMB_FILES})
    for folder in folders:
        for path, relative, info in scan(root / folder, Path(folder)):
            if info is not None:
                files[relative.as_posix()] = path
    return files


def _fingerprint(files):
    hashes = {}
    for name, file in sorted(files.items()):
        player.regular(file)
        hashes[name] = player.digest(file)
    return hashlib.sha256(json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


# Original program and aggregate path+SHA256 of the required local runtime
# (including the original program). No runner or vendor library is distributed.
PINS = {
    "vodka-0.9.0": ("815b6ab5012f08f1cb6d917ce56204da7303aa794b2c5ef74b22354ab74ecb87",
                    "f3a5ebd8afaa916acde9db221a1bc7f7ace4bd4ba6d774f73ae58e803e73f5de"),
    "lmb-0.8.1": ("b5c223483973cadf346830588501bda7d236e008aa8fbc70b55db7ea39efda3d",
                  "85be3469e5d25dffabbb40fb3819dcf52fddb68caf27a8ef97920f7271b1a7b1"),
}


def eligible(target, fingerprint):
    return target in PINS and fingerprint == PINS[target][0]


def _inputs(exe, target):
    files = _runtime(exe, target)
    if (exe.name != RUNNER_PROFILES[target][1] + ".exe"
            or not player.exact(exe, PINS[target][0]) or _fingerprint(files) != PINS[target][1]):
        raise ValueError("Original runtime files changed. Select the complete matching runner folder.")
    return files


def _components(layered):
    if not isinstance(layered, bool):
        raise ValueError("Invalid original player mode.")
    return UPSTREAM_0910 if layered else UPSTREAM_097


def _policy(exe, target, *, layered=False):
    return dict(schema=1, scope=LAYERED_SCOPE if layered else SCOPE,
                titleBuild=BUILD, runner=target, startupAbi=0,
                path=str(exe.resolve()), hostSha256=PINS[target][0], runtime=PINS[target][1],
                componentSha256=_components(layered))


def approved(exe, target, *, layered=False):
    from .core import load
    path = approval_path(exe)
    player.regular(path)
    return path.is_file() and path.stat().st_size <= 32768 and load(path) == _policy(exe, target, layered=layered)


def _vfs_options(layered):
    from .stock_vfs import VFS_OPTIONS
    return VFS_OPTIONS + ("enable_xml_patches=true\n" if layered else "")


def verify(exe, target, *, layered=False):
    """Check stock files against their own inventory, never an adapted build's."""
    components = _components(layered)
    folder = exe.parent
    files = _inputs(exe, target)
    spec = requirements(target, RUNNER_PROFILES[target][0])
    for name, value in spec["agilityFiles"].items():
        if not player.exact(folder / "D3D12" / name, value):
            raise ValueError("Check Direct3D in the private runner folder.")
    if player.conflicts(folder) or any(not player.exact(folder / f, h) for f, h in components.items()):
        raise ValueError("The private runner needs the exact official VISE component set.")
    expected = set(files) | set(components) | {"D3D12/" + n for n in spec["agilityFiles"]}
    for item in folder.iterdir():
        if item.name == "mods":
            continue  # Validated separately against the current startup catalog on every launch.
        for path, rel, info in scan(item, Path(item.name)):
            if (info and path.suffix.casefold() in {".dll", ".exe", ".asi", ".lua", ".luau", ".dxil"}
                    and rel.as_posix() not in expected):
                raise ValueError("Unexpected component in the private runner folder: " + path.name)
    ini = folder / "vise-vfs.ini"
    player.regular(ini)
    if ini.read_text(encoding="ascii") != _vfs_options(layered) or (folder / "vise.ini").exists():
        raise ValueError("Unexpected VISE configuration. Restore the private runner profile.")


def materialize(stock, target, stage, progress, cancelled, *, layered=False):
    from . import managed_player, player_component
    if not isinstance(layered, bool):
        raise ValueError("Invalid original player mode.")
    progress("Verifying original program and graphics files…")
    from .package_storage import require_space
    files = _inputs(stock, target)
    # Private runtime plus extraction room for graphics libraries and VISE.
    require_space(stage, sum(path.stat().st_size for path in files.values()) + 128 * 1024**2,
                  "private runner setup")
    for name, source in files.items():
        managed_player._cancel(cancelled)
        dest = stage / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        copy_verified(source, dest)
    spec = requirements(target, RUNNER_PROFILES[target][0])
    player_component._graphics(stock, stage, spec, progress, cancelled)
    selection = {"layered": True} if layered else {}
    player.extract(player.fetch(progress, cancelled, **selection), stage, **selection)
    (stage / "vise-vfs.ini").write_text(_vfs_options(layered), encoding="ascii")
    verify(stage / stock.name, target, **selection)


def authorize(exe, target, *, consent, layered=False):
    from .managed_player import folder_for
    if not consent or exe.parent != folder_for(exe.parent.parent.parent.name):
        raise PermissionError("Confirm this exact private runner copy and VISE pairing.")
    selection = {"layered": layered} if layered is not False else {}
    verify(exe, target, **selection)
    path = approval_path(exe)
    player.regular(path)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            pending = Path(tmp) / "approval.json"
            pending.write_text(json.dumps(_policy(exe, target, **selection)), encoding="utf-8")
            pending.rename(path)
    if not approved(exe, target, **selection):
        raise ValueError("This folder already has a different approval. Choose a separate profile.")


def available(stock, target, fingerprint):
    if not eligible(target, fingerprint):
        return False
    try:
        _inputs(stock, target)
        return True
    except (ValueError, OSError):
        return False


def launch_environment(inherited):
    disabled = {"VISE_DISABLE_BOOTSTRAP", "VISE_XINPUT_NO_BOOTSTRAP", "LARP_NO_MODS"}
    if any(key.upper() in disabled and value not in ("0", "") for key, value in inherited.items()):
        raise ValueError("Turn off Clean Launch to play with add-ons.")
    # Do not inherit provider switches or private paths from another session.
    return {k: v for k, v in inherited.items()
            if not k.upper().startswith(("VISE_", "VEHICLE_FORGE_", "VEHICLE_SDK_"))
            and k.upper() not in ("LARP_CONFIG", "LARP_DATA_DIR", "LARP_CACHE_DIR",
                                  "LARP_PIPELINE_CACHE_DIR", "LARP_MODS_DIR")}


def runtime_paths(exe, env):
    """Use only the verified runtime copies, retaining live launcher preferences."""
    from .runner_storage import apply_runtime_paths
    for name in ("LARP_DLSS_PATH", "LARP_FSR_PATH", "LARP_XESS_PATH",
                 "LARP_STREAMLINE_DIR", "LARP_SDL_PATH", "LARP_SHADER_REPLACE"):
        env.pop(name, None)
    apply_runtime_paths({"lmbConfig": ""} if exe.name == "larp.exe" else {}, env, exe)
