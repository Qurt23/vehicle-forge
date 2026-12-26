"""Local Studio ownership hints and verified undo copies. Never a source of runtime trust."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import tempfile

from project import load, save
from . import library
from .package_status import revision


def key_for(path):
    if not path:
        return None
    return hashlib.sha256(os.path.normcase(str(Path(path).resolve())).encode()).hexdigest()


def receipt(base, model):
    if not re.fullmatch("[a-z][a-z0-9_]{1,47}", model):
        raise ValueError("Invalid vehicle ID")
    return base/("studio-"+model+".json")


def owns(base, model, project, installed):
    if not project or not installed:
        return False
    try:
        path = receipt(base, model)
        library.ordinary_path(path)
        row = load(path)
        return row["project"] == project and row["revision"] == installed
    except (ValueError, KeyError, TypeError, OSError):
        return False


def record(base, model, project, installed):
    target = receipt(base, model)
    library.ordinary_path(target, missing=True)
    library.ordinary_path(target.with_suffix(".json.tmp"), missing=True)
    # Reinstalling a saved build has no open project. Keep the existing
    # association only for the exact revision in this profile. A matching
    # model ID or an unrelated project open in the editor is insufficient.
    if project is None and target.is_file():
        try:
            previous = load(target)
            if (isinstance(previous, dict) and previous.get("revision") == installed
                    and isinstance(previous.get("project"), str)
                    and re.fullmatch("[0-9a-f]{64}", previous["project"])):
                return
        except (ValueError, OSError):
            pass
    save(target, dict(project=project, revision=installed))


def backup(base, model, expected):
    """Preserve exactly the reviewed package before replacing it on disk."""
    source = library.installation_folder(base)/model
    row = library.check_build(source)
    if revision(row) != expected:
        raise ValueError("Installed vehicle changed. Check the library and retry.")
    names = library.package_inventory(source, row)
    history = source.parent/".history"
    library.ordinary_path(history, missing=True)
    history.mkdir(exist_ok=True)
    destination = history/expected
    library.ordinary_path(destination, missing=True)
    if not destination.exists():
        from .package_storage import require_space
        require_space(history, sum((source/name).stat().st_size for name in names) + 2**20, "update backup")
        with tempfile.TemporaryDirectory(dir=history) as stage:
            pending = Path(stage)/model
            pending.mkdir()
            for name in names:
                shutil.copyfile(source/name, pending/name)
            if revision(library.check_build(pending)) != expected:
                raise ValueError("Backup verification failed. Installation unchanged.")
            pending.rename(destination)
    if revision(library.check_build(destination)) != expected:
        raise ValueError("The previous vehicle could not be verified. Installation unchanged.")
    return destination


def saved_path(base, selection):
    """Derive paths from owned roots again in the worker, never from a UI path."""
    from .package_storage import builds, profile
    home, _ = profile(base)
    if selection["history"]:
        root = library.installation_folder(base)/".history"
    else:
        root = builds(home)
    child = selection["folder"]
    if not child or child in (".", "..") or Path(child).name != child or ":" in child:
        raise ValueError("Invalid saved build")
    if selection.get("interrupted"):
        if not selection["history"] or child != ".previous-"+selection["model"]:
            raise ValueError("Invalid interrupted installation")
        root = root.parent
    source = root/child
    if not selection["history"]:
        source = source/"native"
    library.ordinary_path(source)
    row = library.check_build(source)
    if row["modelId"] != selection["model"] or revision(row) != selection["revision"]:
        raise ValueError("Saved package changed. Refresh the library.")
    return source


def saved_packages(base, history=False, model=None):
    from datetime import datetime
    from .package_storage import builds, profile
    from .package_preflight import manifest
    home, _ = profile(base)
    root = library.installation_folder(base)/".history" if history else builds(home)
    entries = []
    if root.is_dir():
        library.ordinary_path(root)
        entries.extend(root.glob("*/package.json" if history else "*/native/package.json"))
    if history:
        # A power loss can leave the prior installation beside the target,
        # including before the first history directory has been created.
        entries.extend(root.parent.glob(".previous-*/package.json"))
    rows = []
    for path in entries:
        try:
            row = manifest(path.parent)
            interrupted = history and path.parent.parent == root.parent
            if interrupted and path.parent.name != ".previous-"+row["modelId"]:
                continue
            if model and model != row["modelId"]:
                continue
            folder = path.parent if history else path.parent.parent
            when = datetime.fromtimestamp(path.stat().st_mtime)
            title = f"{library.display_name(row['identity'])}  ·  v{row['identity']['version']}  ·  {when:%d %b %Y %H:%M}"
            selection = dict(folder=folder.name, history=history, model=row["modelId"], revision=revision(row))
            if interrupted:
                title = "Interrupted installation · "+title
                selection["interrupted"] = True
            rows.append((when, title, selection))
        except (ValueError, KeyError, TypeError, OSError):
            continue
    return [(label, data) for _,label,data in sorted(rows, key=lambda row:row[0], reverse=True)]
