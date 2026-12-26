"""Experimental transport for an already verified Vehicle Forge startup snapshot.

The ordinary VISE stream loader is independent from host phase notifications.
Stream indices alone do not prove model registration, lookup, or handling.
This module grants no runner capability and never edits a runner installation.
"""
import hashlib
from pathlib import Path
import re
import tempfile
import xml.etree.ElementTree as ET

from . import layered_startup
from .core import digest, load, model_hash
from metadata_control import hash32
from .library import ordinary_path
from .package_storage import copy_verified, scan

CHANGESET = "changesets/ccs_core_vehicle_nonrpf.meta"
HANDLING = "sdk_addons/vehiclehandling.zmt"
VFS_OPTIONS = (
    "[vfs]\nenabled=true\nenable_stream_overrides=true\n"
    "log_redirects=true\nlog_first_hits=true\nallow_rpf_overrides=false\n"
)
_MAX_PATH_BYTES = 250  # VISE stream_index, vfs_index and xml_patch_store (UTF-8)
_TYPES = {".zft": 3, ".zmt": 11}


def stream_keys(models, handling):
    """Match the compiler's complete base, high, mid, info and optional handling set."""
    keys = {}
    seen = set()
    for model in models:
        if not re.fullmatch(r"[a-z][a-z0-9_]{1,47}", model):
            raise ValueError("Invalid vehicle identifier")
        files = [model + suffix + ".zft" for suffix in ("", "_hi", "_mid")]
        files.append(model + "_vehicleinfostr.zmt")
        if model in handling:
            files.append(model + "_handlinginfo.zmt")
        for filename in files:
            stem, ext = filename.rsplit(".", 1)
            key = model_hash(stem) if ext == "zft" else "%08x" % hash32(stem)
            if filename in keys or not int(key, 16) or key in seen:
                raise ValueError("Duplicate or invalid stream key: " + filename)
            keys[filename] = key
            seen.add(key)
    if set(handling) - set(models):
        raise ValueError("Unknown private handling owner")
    return keys


def _validate_paths(layer, plan, layered):
    """Reject paths VISE would silently skip before replacing any existing layer."""
    paths = [layer / name for name in plan]
    if layered and plan:
        paths.append(layer / ".vise_cache" / _cache_leaf(b""))
    if any(len(str(path.absolute()).encode("utf-8")) > _MAX_PATH_BYTES for path in paths):
        raise ValueError("VISE cannot load these files here. Choose a shorter workspace path.")


def _mounts(keys, private, layered):
    """Expose the same assets on both paths. Only the startup declaration changes."""
    plan = {"stream/addon/" + name: "sdk_addons/" + name for name in keys}
    if keys:
        if layered:
            plan[layered_startup.PATCH] = layered_startup.PATCH
        else:
            plan["common/" + CHANGESET] = CHANGESET
        for name in keys:
            plan["common/sdk_addons/" + name] = "sdk_addons/" + name
        if private:
            plan["common/" + HANDLING] = HANDLING
            plan["common/" + HANDLING.removesuffix(".zmt")] = HANDLING
    return plan


def _check_patch(path, models, handling, fingerprint):
    ordinary_path(path)
    expected = layered_startup.instructions(models, handling)
    if (not path.is_file() or path.stat().st_nlink != 1 or path.stat().st_size != len(expected)
            or hashlib.sha256(expected).hexdigest() != fingerprint or path.read_bytes() != expected):
        raise ValueError("Unexpected VISE startup instructions")
    return expected


def _plan(provider, index):
    keys = stream_keys(index["models"], index["handling"])
    lines = (provider / "resources.tsv").read_text(encoding="ascii").splitlines()
    if sorted(lines) != sorted(name + "\t" + key for name, key in keys.items()):
        raise ValueError("Startup resource index differs from installed models")
    layered = index.get("layeredVfs") is True
    declaration = layered_startup.PATCH if layered else CHANGESET
    plan = _mounts(keys, index["handling"], layered)
    expected = set(plan.values()) | {declaration, "resources.tsv", "vehicles.lang", "startup.deflate"}
    if expected != set(index["stagedFiles"]):
        raise ValueError("Unexpected startup resource set")
    if layered:
        _check_patch(provider / declaration, index["models"], index["handling"], index["stagedFiles"][declaration])
    else:
        items = ET.parse(provider / CHANGESET).findall("./fileList/Item")
        streams = [x.findtext("filename") for x in items if x.findtext("fileType") == "STREAMING_FILE"]
        if sorted(streams) != sorted("common:/" + name for name in expected if name.endswith(".zft")):
            raise ValueError("Startup fragment declarations differ from the resource index")
        if index["handling"]:
            paths = [x.findtext("filename") for x in items if x.findtext("fileType") == "HANDLING_FILE"]
            if paths != ["common:/" + HANDLING.removesuffix(".zmt")]:
                raise ValueError("Missing private handling declaration")
    if index["handling"] and index["stagedFiles"][HANDLING] != index["handlingDigest"]:
        raise ValueError("Different handling catalog")
    return plan


def stage_layer(provider: Path, destination: Path, *, body, revisions):
    """Stage only under a new private destination, after startup verification.

    The caller holds the package lock and supplies the expected body and revisions
    from the existing verified compiler/installer. Never adopt or merge mods.
    """
    ordinary_path(destination, missing=True)
    if destination.exists() or destination.resolve().is_relative_to(provider.resolve()):
        raise ValueError("Choose a fresh isolated VFS directory")
    actual = {}
    shared = False
    for path, relative, info in scan(provider, Path(".")):
        if info is not None:
            shared |= path.stat().st_nlink != 1
            actual[relative.as_posix()] = digest(path)
    index = load(provider / "index.json")
    if index.get("layeredVfs") is True and shared:
        raise ValueError("Shared startup resource")
    if (index["body"] != body or index["models"] != sorted(revisions)
            or index["revisions"] != revisions or actual.pop("index.json") != digest(provider / "index.json")
            or actual != index["stagedFiles"]):
        raise ValueError("Stale or changed startup snapshot")
    plan = _plan(provider, index)
    # Both native discovery paths use independent files. Count each destination.
    from .package_storage import require_space
    require_space(destination.parent, sum((provider/src).stat().st_size for src in plan.values()) + 1024**2,
                  "private VFS preparation")
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix=".vfs-") as tmp:
        layer = Path(tmp) / "mods"
        layer.mkdir()
        for relative, source in sorted(plan.items()):
            target = layer / relative
            target.parent.mkdir(exist_ok=True, parents=True)
            copy_verified(provider / source, target)
            if digest(target) != actual[source]:
                raise ValueError("Changed during VFS preparation: " + source)
        layer.rename(destination)
    return {name: actual[src] for name, src in plan.items()}


_EVENT = re.compile(
    r"\[stream:(bound|registered_addon)\] (.+) "
    r"\((?:registered add-on: )?rawIdx=(\d+) typeId=(\d+) (rsc|strIdx)=(\d+)\)$"
)


def observed_slots(lines, folder: Path, expected):
    """Require one matched bind and registration per file in one fresh log."""
    bound, slots = {}, {}
    raw_ids, stream_ids = set(), set()
    for line in lines:
        if "[stream:bound]" not in line and "[stream:registered_addon]" not in line:
            continue
        event = _EVENT.search(line.rstrip())
        if not event:
            raise ValueError("Unrecognized VISE registration record")
        action, file, raw, kind, field, value = event.groups()
        path = Path(file)
        name = path.name
        if path.parent != folder or name not in expected or _TYPES.get(path.suffix) != int(kind):
            raise ValueError("Unexpected stream or resource type: " + name)
        raw, value = int(raw), int(value)
        if action == "bound":
            if field != "rsc" or value != 1 or name in bound or raw in raw_ids:
                raise ValueError("Ambiguous VISE binding: " + name)
            raw_ids.add(raw)
            bound[name] = raw
        else:
            if (field != "strIdx" or value in {0, 0xFFFFFFFF} or bound.get(name) != raw
                    or name in slots or value in stream_ids):
                raise ValueError("Ambiguous VISE slot: " + name)
            stream_ids.add(value)
            slots[name] = value
    if set(slots) != set(expected):
        raise ValueError("Incomplete VISE stream registrations")
    return slots


def _cache_leaf(raw_patch):
    # VISE 0.9.10 xml_patch_store.hpp, cache_hash and cache_file_name.
    # This is a filename, never proof that the cached XML is valid.
    value = 14695981039346656037
    for byte in layered_startup.TARGET.encode("ascii") + raw_patch + b"\n":
        value = ((value ^ byte) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return f"{value:016x}.meta"


def _inventory(layer, *, layered=False):
    files, directories, cache = {}, set(), set()
    for path, relative, info in scan(layer, Path(".")):
        name = relative.as_posix()
        if info is None:
            directories.add(name)
        elif path.stat().st_nlink != 1:
            raise ValueError("Shared file in private VFS layer")
        elif layered and relative.parent == Path(".vise_cache"):
            cache.add(path.name)
        else:
            if path.suffix not in (".meta", ".zft", ".zmt", "") and not (layered and name == layered_startup.PATCH):
                raise ValueError("Unexpected file in private VFS layer")
            files[name] = digest(path)
    if layered:
        # Derive ownership from the *previous* layer, even during uninstall.
        # A receipt alone must never authorize deleting arbitrary paths.
        def owners(suffix):
            return sorted(Path(name).name.removesuffix(suffix) for name in files
                          if name.startswith("stream/addon/") and name.endswith(suffix))

        models, handling = owners("_vehicleinfostr.zmt"), owners("_handlinginfo.zmt")
        plan = _mounts(stream_keys(models, handling), handling, True)
        if set(files) != set(plan):
            raise ValueError("Unexpected files in the private VFS layer")
        allowed = {"."} | {parent.as_posix() for name in plan for parent in Path(name).parents}
        if models:
            patch = layered_startup.PATCH
            raw = _check_patch(layer / patch, models, handling, files[patch])
            allowed.add(".vise_cache")
            leaf = _cache_leaf(raw)
            if cache - {leaf, leaf + ".tmp"}:
                raise ValueError("Unexpected file in the VISE cache")
        if directories - allowed:
            raise ValueError("Unexpected directory in private VFS layer")
    return files


def _check_receipt(receipt, files):
    ordinary_path(receipt)
    if not receipt.is_file() or receipt.stat().st_nlink != 1 or receipt.stat().st_size > 1024 * 1024:
        raise ValueError("Invalid VFS inventory")
    if load(receipt) != files:
        raise ValueError("The private mods folder changed. Preserve other mods separately.")


def _discard_cache(layer, index):
    # Detach atomically, then recheck before cleanup in case a file was added
    # after the inventory check. VISE creates its own directory on first use.
    from contextlib import ExitStack
    cache = layer / ".vise_cache"
    raw = layered_startup.instructions(index["models"], index["handling"])
    leaf = _cache_leaf(raw)
    with tempfile.TemporaryDirectory(dir=layer.parent, prefix=".exchange-") as tmp, ExitStack() as transaction:
        old = Path(tmp) / "old-cache"
        cache.rename(old)
        transaction.callback(old.rename, cache)
        for path, relative, info in scan(old, Path(".")):
            if info is None and relative == Path("."):
                continue
            if info is None or path.stat().st_nlink != 1 or relative.as_posix() not in {leaf, leaf + ".tmp"}:
                raise ValueError("The private VISE cache changed during preparation")
        transaction.pop_all()


def prepare_launch(folder, provider, index):
    """Reuse or exchange a complete owned layer while the caller holds the lock."""
    from contextlib import ExitStack
    from .core import save
    layer = folder / "mods"
    receipt = folder / "forge-layer.json"
    ordinary_path(layer, missing=True)
    ordinary_path(receipt, missing=True)
    if layer.exists() != receipt.exists():
        raise ValueError("Incomplete or unmanaged mods folder. Restore the private runner profile.")
    plan = _plan(provider, index)
    layered = index.get("layeredVfs") is True
    _validate_paths(layer, plan, layered)
    expected = {name: index["stagedFiles"][src] for name, src in plan.items()}
    replacing = receipt.exists()
    if replacing:
        current = _inventory(layer, layered=layered)
        _check_receipt(receipt, current)
        if current == expected:
            if layered and (layer / ".vise_cache").exists():
                _discard_cache(layer, index)
            return False
    with tempfile.TemporaryDirectory(dir=folder, prefix=".exchange-") as tmp:
        pending, previous = Path(tmp) / "new", Path(tmp) / "old"
        actual = stage_layer(provider, pending, body=index["body"], revisions=index["revisions"])
        if actual != expected:
            raise ValueError("Startup inputs changed during preparation")
        with ExitStack() as transaction:
            if replacing:
                layer.rename(previous)
                transaction.callback(previous.rename, layer)
                if layered:
                    # Staging large assets takes time. Revalidate the detached
                    # tree before retiring it, preserving late user changes.
                    _check_receipt(receipt, current)
                    if _inventory(previous, layered=True) != current:
                        raise ValueError("The private mods folder changed during preparation")
            elif layered:
                ordinary_path(receipt, missing=True)
                if receipt.exists():
                    raise ValueError("Unexpected VFS inventory")
            pending.rename(layer)
            transaction.callback(layer.rename, pending)
            save(receipt, expected)
            transaction.pop_all()
    return True
