"""Experimental transport for an already verified Vehicle Forge startup snapshot.

The ordinary VISE stream loader is independent from host phase notifications.
Stream indices alone do not prove model registration, lookup, or handling.
This module grants no runner capability and never edits a runner installation.
"""
from pathlib import Path
import re
import tempfile
import xml.etree.ElementTree as ET

from metadata_control import hash32
from project import digest, load, model_hash
from .library import ordinary_path
from .package_storage import copy_verified, scan

CHANGESET = "changesets/ccs_core_vehicle_nonrpf.meta"
HANDLING = "sdk_addons/vehiclehandling.zmt"
VFS_OPTIONS = (
    "[vfs]\nenabled=true\nenable_stream_overrides=true\n"
    "log_redirects=true\nlog_first_hits=true\nallow_rpf_overrides=false\n"
)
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


def _plan(provider, index):
    keys = stream_keys(index["models"], index["handling"])
    lines = (provider / "resources.tsv").read_text(encoding="ascii").splitlines()
    if sorted(lines) != sorted(name + "\t" + key for name, key in keys.items()):
        raise ValueError("Startup resource index differs from installed models")
    expected = {"sdk_addons/" + name for name in keys}
    items = ET.parse(provider / CHANGESET).findall("./fileList/Item")
    streams = [x.findtext("filename") for x in items if x.findtext("fileType") == "STREAMING_FILE"]
    if sorted(streams) != sorted("common:/" + name for name in expected if name.endswith(".zft")):
        raise ValueError("Startup fragment declarations differ from the resource index")
    if index["handling"]:
        paths = [x.findtext("filename") for x in items if x.findtext("fileType") == "HANDLING_FILE"]
        if paths != ["common:/" + HANDLING.removesuffix(".zmt")]:
            raise ValueError("Missing private handling declaration")
        expected.add(HANDLING)
        if index["stagedFiles"][HANDLING] != index["handlingDigest"]:
            raise ValueError("Different handling catalog")
    if expected | {CHANGESET, "resources.tsv", "vehicles.lang", "startup.deflate"} != set(index["stagedFiles"]):
        raise ValueError("Unexpected startup resource set")
    # Keep the original declarations and supply the files for both discovery
    # mechanisms. Do not mount the global handling table as an individual stream.
    plan = {"stream/addon/" + name: "sdk_addons/" + name for name in keys}
    if keys:
        plan["common/" + CHANGESET] = CHANGESET
        for relative in expected:
            plan["common/" + relative] = relative
        if index["handling"]:
            plan["common/" + HANDLING.removesuffix(".zmt")] = HANDLING
    return plan


def stage_layer(provider: Path, destination: Path, *, body, revisions):
    """Stage only under a new private destination, after startup verification.

    The caller holds the package lock and supplies the expected body and revisions
    from the existing verified compiler/installer. Never adopt or merge mods.
    """
    ordinary_path(destination, missing=True)
    if destination.exists() or destination.resolve().is_relative_to(provider.resolve()):
        raise ValueError("Choose a fresh isolated VFS directory")
    actual = {relative.as_posix(): digest(path)
              for path, relative, info in scan(provider, Path(".")) if info is not None}
    index = load(provider / "index.json")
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


def _inventory(layer):
    files = {}
    for path, relative, info in scan(layer, Path(".")):
        if info is not None:
            if path.stat().st_nlink != 1 or path.suffix not in (".meta", ".zft", ".zmt", ""):
                raise ValueError("Unexpected file in private VFS layer")
            files[relative.as_posix()] = digest(path)
    return files


def prepare_launch(folder, provider, index):
    """Reuse or exchange a complete owned layer while the caller holds the lock."""
    from contextlib import ExitStack
    from project import save
    layer = folder / "mods"
    receipt = folder / "forge-layer.json"
    ordinary_path(layer, missing=True)
    ordinary_path(receipt, missing=True)
    if layer.exists() != receipt.exists():
        raise ValueError("Incomplete or unmanaged mods folder. Restore the private runner profile.")
    plan = _plan(provider, index)
    expected = {name: index["stagedFiles"][src] for name, src in plan.items()}
    replacing = receipt.exists()
    if replacing:
        if receipt.stat().st_nlink != 1 or receipt.stat().st_size > 1024 * 1024:
            raise ValueError("Invalid VFS inventory")
        current = _inventory(layer)
        if current != load(receipt):
            raise ValueError("The private mods folder changed. Preserve other mods separately.")
        if current == expected:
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
            pending.rename(layer)
            transaction.callback(layer.rename, pending)
            save(receipt, expected)
            transaction.pop_all()
    return True
