"""Activate a complete managed workspace with a single settings-file replacement."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile
import uuid

import project_library
from vehicle_runtime.package_storage import scan, copy_verified
import workspace_paths as paths
from project import load
from vehicle_runtime import library, package_storage as packages


def atomic_json(path, obj):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        tmp = Path(handle.name)
    try:
        tmp.write_text(json.dumps(obj, indent=2, allow_nan=False), encoding="utf-8")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def redirect(value, mappings):
    if isinstance(value, str) and Path(value).is_absolute():
        path = Path(value)
        for old, new in mappings:
            if path.is_relative_to(old) and ".." not in path.parts:
                return str(new/path.relative_to(old))
    return value


def inventory(home):
    """Enumerate managed roots only. Never traverse the whole AppData or runner tree."""
    current = paths.root(home)
    projects = project_library.location(home)
    builds = packages.builds(home)
    library.ordinary_path(projects)
    if not projects.is_dir() or projects == Path(projects.anchor):
        raise ValueError("Reconnect the project library before copying.")
    yield projects, Path("Projects")
    for item in builds.iterdir():
        if item.name.startswith((".vf-installed-", ".vf-copy-")):
            continue
        if builds == current/"Builds" or (item/"native/package.json").is_file() or (item/"job.json").is_file():
            yield item, Path("Builds")/item.name
    for item in current.iterdir():
        if item.name in ("References","GameData","Compression","Jobs","Thumbnails","Recovery",
                         "Logs","reference-v1.json","error.log","build.log") or (
                item.name.startswith("restore-") and (item/"previous.deflate").is_file()):
            yield item, Path(item.name)
    bases = [home]
    if (home/"Runners").is_dir():
        bases.extend(p/"VehicleForge" for p in (home/"Runners").iterdir()
                     if re.fullmatch("[0-9a-f]{24}", p.name) and (p/"VehicleForge").is_dir())
    for base in bases:
        store = packages.installed(base)
        packages.check_folder(store)
        for entry in store.iterdir():
            if entry.name.startswith(".") or not (entry/"package.json").is_file():
                raise ValueError("Resolve pending backups or incomplete installed packages before migration.")
        yield store, Path("Builds")/STORE/packages.profile(base)[1]


STORE = ".vf-installed-"


def snapshot(home, target, key):
    files = {}
    mappings = []
    for source, rel in inventory(home):
        if rel.parts[:2] == ("Builds", STORE):
            rel = Path("Builds")/(STORE+key)/rel.name
        if source.is_relative_to(target) or target.is_relative_to(source):
            raise ValueError("Workspace and source folders must not overlap.")
        mappings.append((source, target/rel))
        for path, dest, info in scan(source, rel):
            if dest in files:
                raise ValueError("Conflicting workspace entry: " + str(dest))
            files[dest] = (path, info)
    return files, mappings


def remap(stage, target, files, mappings):
    """Change references only in staged copies, never external game or source paths."""
    def thumb(path):
        return stage/"Thumbnails"/(hashlib.sha256(str(path).casefold().encode()).hexdigest()+".png")

    for rel, (original, info) in files.items():
        if not info:
            continue
        file = stage/rel
        is_project = rel.parts[0] in ("Projects", "Recovery") and (
            file.suffix.lower() == ".vehicle" or file.name == "vehicle.json")
        is_index = rel == Path("reference-v1.json") or (
            rel.parent == Path("GameData") and re.fullmatch("reference-[0-9a-f]{64}.json", file.name))
        if is_project or is_index:
            data = load(file)
            if isinstance(data, dict) and "source" in data:
                value = redirect(data["source"], mappings)
                if value != data["source"]:
                    data["source"] = value
                    atomic_json(file, data)
            if is_project and thumb(original).is_file() and not thumb(target/rel).exists():
                copy_verified(thumb(original), thumb(target/rel))
        if file.name == "package.json" and rel.parts[0] == "Builds" and (
                file.parent.name == "native" or rel.parts[1].startswith(STORE)):
            row = library.check_build(file.parent)
            if rel.parts[1].startswith(STORE) and row["modelId"] != file.parent.name:
                raise ValueError("Package identity mismatch")
    profiles = stage/"GameData/profiles-v1.json"
    if profiles.is_file():
        from game_resources import cache_key
        data = load(profiles)
        for row in data["profiles"].values():
            before = profiles.parent/cache_key(row)
            for field in ("catalog", "changeset"):
                row[field] = redirect(row.get(field, ""), mappings)
            after = profiles.parent/cache_key(row)
            if before != after and before.exists():
                if after.exists():
                    if project_library.fingerprint(before) != project_library.fingerprint(after):
                        raise ValueError("Conflicting reference indexes")
                else:
                    copy_verified(before, after)
        atomic_json(profiles, data)


def activate(home, target, *, migrate=False, confirm=None):
    """The previous selection remains authoritative until the final atomic write."""
    target = packages.check_folder(target, write=True).resolve(strict=True)
    with library.locked():
        state = paths.state(home)
        known = {Path(p): k for k,p in state["locations"].items()}
        known[home] = ""
        if target == paths.location(home):
            return []
        if target in known:
            if migrate:
                raise ValueError("Use an empty folder for migration. Switch without copying to reopen an existing workspace.")
            key = known[target]
            if key:
                paths.verify(target, key)
            state["active"] = key
            atomic_json(home/paths.SETTINGS, state)
            return []
        from game_resources import check_output
        check_output(target)
        if (target == Path(target.anchor) or any(target.iterdir()) or
                any(target.is_relative_to(p) or p.is_relative_to(target) for p in known)):
            raise ValueError("Choose an empty dedicated folder outside existing workspaces.")
        for path in (packages.location(home), project_library.location(home)):
            if target.is_relative_to(path) or path.is_relative_to(target):
                raise ValueError("Choose a folder outside the current project and package directories.")
        key = uuid.uuid4().hex
        files, mappings = snapshot(home,target,key) if migrate else ({},[])
        required = sum(info[0] for _,info in files.values() if info)
        free = shutil.disk_usage(target).free
        if free <= required:
            raise ValueError(f"Insufficient storage. Required {required:,} bytes, available {free:,} bytes.")
        if confirm and not confirm(required, free):
            return None
        with tempfile.TemporaryDirectory(dir=target, prefix=".vf-copy-") as work:
            stage = Path(work)
            for name in ("Projects","Builds","Jobs","Recovery","Thumbnails","Logs"):
                (stage/name).mkdir()
            (stage/"Builds"/(STORE+key)).mkdir()
            for rel, (source, info) in files.items():
                dest = stage/rel
                if info is None:
                    dest.mkdir(parents=True, exist_ok=True)
                else:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    copy_verified(source, dest)
            if migrate:
                remap(stage, target, files, mappings)
                if snapshot(home,target,key)[0] != files:
                    raise ValueError("Workspace changed during migration. Close other jobs and retry.")
            published = []
            try:
                for child in list(stage.iterdir()):
                    dest = target/child.name
                    if dest.exists():
                        raise ValueError("Conflicting destination: " + str(dest))
                    child.rename(dest)
                    published.append(dest)
                paths.verify(target, key)
                state.setdefault("stores", {})[key] = [
                    p.name for p in (target/"Builds"/(STORE+key)).iterdir()
                ]
                state["locations"][key] = str(target)
                state["active"] = key
                atomic_json(home/paths.SETTINGS, state)
            except BaseException:
                for item in reversed(published):
                    item.rename(stage/item.name)
                raise
        return mappings
