"""Read-only comparison of one profile's library, staged startup and launched session."""
import ctypes
import hashlib
import json
from pathlib import Path
from project import load, save


def revision(row):
    return hashlib.sha256(json.dumps(row, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def process_stamp(pid):
    """Distinguish a live launcher child from a recycled PID."""
    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype = ctypes.c_void_p
    handle = k.OpenProcess(0x1000, False, pid)
    if not handle:
        return None
    h = ctypes.c_void_p(handle)
    try:
        times = (ctypes.c_ulonglong * 4)()
        if k.GetProcessTimes(h, *(ctypes.byref(times, i*8) for i in range(4))) and not times[1]:
            return times[0]
    finally:
        k.CloseHandle(h)


def record_launch(base, pid, index):
    stamp = process_stamp(pid)
    if stamp:
        save(base/"studio-active.json", dict(pid=pid, stamp=stamp, models=index["models"],
                                              revisions=index.get("revisions", {})))


def compare(rows, staged, active):
    installed = {r["modelId"]: revision(r) for r in rows}
    states = {}
    for model in sorted(installed.keys() | staged.keys() | active.keys()):
        labels = []
        if model in installed:
            labels.append("Installed")
        if model in staged:
            labels.append("Staged")
        if model in active:
            labels.append("Active session")
        if model not in installed:
            labels.append("Pending removal" if model in staged else "Restart to remove")
        elif model not in staged:
            labels.append("Pending install")
        elif not staged[model]:
            labels.append("Rebuild to verify")
        elif installed[model] != staged[model]:
            labels.append("Pending update")
        elif active and active.get(model) != staged[model]:
            labels.append("Restart required")
        states[model] = " / ".join(labels)
    return states


def snapshot(base, rows):
    staged, active = {}, {}
    note = "Local library only. Configure the isolated runner before staging."
    def unpack(data):
        return {name:data.get("revisions", {}).get(name) for name in data["models"]}
    try:
        session = load(base/"studio-active.json")
        if session["stamp"] and process_stamp(session["pid"]) == session["stamp"]:
            active = unpack(session)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, ctypes.ArgumentError):
        pass
    if (base/"multi-host.json").is_file():
        try:
            cfg = load(base/"multi-host.json")
            root = Path(cfg["root"]).resolve()
            provider = (root/cfg["provider"]).resolve()
            if provider.name != "vise_addons" or not provider.is_relative_to(root/"data"):
                raise ValueError("Invalid provider path")
            if not rows and not active and not provider.exists():
                from metadata_append import BASE_SHA
                if cfg.get("lastBody") == BASE_SHA and root.is_dir():
                    return {}, "Choose a vehicle and use Compile & Install to prepare your first launch."
            index = load(provider/"index.json")
            if index["body"] != cfg["lastBody"]:
                raise ValueError("Startup snapshot mismatch")
            from .package_storage import storage_id
            if index.get("packageStore") != storage_id(base):
                raise ValueError("Package storage changed")
            staged = unpack(index)
            note = "Startup staged. Launch to use staged packages."
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            note = "Startup missing or invalid. Rebuild startup before launch."
    states = compare(rows, staged, active)
    if any("Pending" in s or "Rebuild" in s for s in states.values()):
        note += " Close the runner, rebuild startup and restart."
    elif active:
        note = "Restart to apply staged changes." if active != staged else "Active Studio session."
    return states, note


def startup_evidence(log):
    """Report observed events only. Session output cannot authorize a build."""
    import re
    from .library import ordinary_path
    try:
        ordinary_path(log)
        with log.open("rb") as stream:
            # These messages precede the game loop. Never scan an unbounded game log.
            lines = stream.read(1024 * 1024).splitlines()
    except (ValueError, OSError):
        return "pending"
    active = owner = coordinator = selected = notified = None
    for i, line in enumerate(lines):
        if line == b"VEHICLE_FORGE_STARTUP_ARCHIVE_OVERLAY_V1 active":
            if active is not None or owner is not None:
                return "unexpected archive timing"
            active = i
        elif line == b"VEHICLE_FORGE_STARTUP_ARCHIVE_OVERLAY_V1 selected":
            if active is None or selected is not None:
                return "unexpected archive selection"
            selected = i
        elif match := re.fullmatch(rb"VISE_BRIDGE owner=([1-9]\d*)", line):
            if owner is not None or active is None:
                return "unexpected startup owner"
            owner = match[1]
        elif line.startswith(b"VISE_COORDINATOR caller="):
            if owner is None or coordinator is not None:
                return "unexpected coordinator"
            coordinator = i
        elif line == b"VISE_BRIDGE core unavailable":
            return "VISE core unavailable"
        elif match := re.fullmatch(rb"VISE_BRIDGE thread=(\d+) state=(\d+) status=(\d+)", line):
            if notified is not None or coordinator is None or match.groups() != (owner, b"2", b"4"):
                return "startup notification rejected"
            notified = i
    if notified is None or selected is None:
        return "pending"
    return "observed"
