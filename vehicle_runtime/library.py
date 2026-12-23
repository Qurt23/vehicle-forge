"""Private local installation catalog. Nothing here writes into a game directory."""
from project import *
from .package_storage import installed
from contextlib import contextmanager
import msvcrt
import stat

def ordinary_path(path, *, missing=False):
    """Reject Windows reparse points along a local package path."""
    path = path.absolute()
    for part in reversed((path, *path.parents)):
        try:
            info = part.lstat()
        except FileNotFoundError:
            if missing and part == path:
                return
            raise
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("Linked vehicle package path")


def installation_folder(base):
    """Allow a new default library, but reject disappearance of installed data."""
    folder = installed(base)
    ordinary_path(folder, missing=True)
    if folder.exists():
        if not folder.is_dir():
            raise ValueError("Invalid installed library directory. Check Settings > Workspace.")
    else:
        from .package_storage import runtime_data
        output = runtime_data(base)
        catalog = output/"catalog.json"
        index = output/"addons.tsv"
        ordinary_path(catalog, missing=True)
        ordinary_path(index, missing=True)
        if ((catalog.exists() and load(catalog) != []) or
                (index.exists() and index.read_bytes().strip())):
            raise ValueError("Installed library is missing. Restore the package directory or check Settings > Workspace.")
    return folder


def verified_labels(item):
    from identity_text import labels
    name = item["modelId"]
    if item["labelVersion"] != 1:
        raise ValueError("Unsupported localization version")
    texts = labels(name, item["identity"])
    if item.get("localization") != {f"{k:08x}": v for k, v in texts.items()}:
        raise ValueError(f"Identity text mismatch: {name}. Recompile the vehicle and reinstall it.")
    return texts


def check_build(path):
    from .package_preflight import manifest
    item=manifest(path)
    from donor_profiles import package_profile
    package_profile(item)
    import handling_catalog
    handling_catalog.validate(item.get("handlingOverrides",{}),item.get("privateHandlingInfo",False))
    if "labelVersion" in item:
        verified_labels(item)
    model=item["modelId"]
    if not re.fullmatch("[a-z][a-z0-9_]{1,47}",model) or model_hash(model)!=item["modelHash"]:
        raise ValueError("Invalid native identity")
    expected={model+s for s in (".zft","_hi.zft","_mid.zft","_vehicleinfostr.zmt")}
    if ("handlingRevision" in item and (type(item["handlingRevision"]) is not int
            or item["handlingRevision"]!=2 or item.get("privateHandlingInfo") is not True)):
        raise ValueError("Invalid handling profile revision")
    if item.get("handlingOverrides") and item.get("handlingRevision")!=2:
        raise ValueError("Recompile to apply private handling overrides")
    if item.get("privateHandlingInfo"):expected.add(model+"_handlinginfo.zmt")
    if set(item["files"])!=expected:raise ValueError("Missing or unexpected native resources")
    for name,value in {**item["files"],"startup.body":item["startupBody"]}.items():
        resource = path/name
        try:
            ordinary_path(resource)
        except FileNotFoundError as exc:
            raise ValueError("Missing native resource: "+name) from exc
        if not resource.is_file() or resource.stat().st_size > 1024**3:
            raise ValueError("Invalid resource size or type: "+name)
        if digest(resource)!=value:raise ValueError("Invalid resource: "+name)
    return item

def package_inventory(folder, row):
    names = {"package.json", "startup.body", *row["files"]}
    if {p.name for p in folder.iterdir()} != names:
        raise ValueError("Extra files in the installed vehicle folder. Move them to a safe location before updating.")
    return names


def _restore_interrupted(base, model, prior, target, displaced, current):
    """Called under the library lock only after a complete, explicitly reviewed preflight."""
    if target.exists():
        # Keep a verified fallback even if interrupted again between renames.
        from .studio_history import backup
        backup(base, model, current[model])
        target.rename(displaced)
    try:
        prior.rename(target)
        try:
            refresh(base)
        except Exception:
            target.rename(prior)
            raise
    except Exception:
        if displaced.exists():
            displaced.rename(target)
        raise


def discover(base=None):
    base=base or HOME
    hashes=set()
    for path in installation_folder(base).glob("*/package.json"):
        if path.parent.name.startswith("."):continue
        row=check_build(path.parent)
        if path.parent.name!=row["modelId"]:raise ValueError("Invalid installation folder")
        if row["modelHash"] in hashes:raise ValueError("Duplicate installed vehicle identity")
        hashes.add(row["modelHash"])
        yield row

@contextmanager
def locked():
    lock = HOME/"library.lock"
    ordinary_path(lock, missing=True)
    try:
        handle = lock.open("a+b")
    except PermissionError as exc:
        raise PermissionError("Cannot open the vehicle library lock. Check write access and close other installers, then retry.") from exc
    with handle as f:
        f.seek(0)
        try:
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        except PermissionError as exc:
            raise PermissionError("Cannot lock the vehicle library. Wait for other installs or launches to finish, then retry.") from exc
        try:yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)

def publish(model,source=None,base=None,*,reviewed=None):
    base=base or HOME
    if not re.fullmatch("[a-z][a-z0-9_]{1,47}",model):raise ValueError("Bad model ID")
    if source:
        from native_preflight import check_package
        metadata=check_build(source)
        if metadata["modelId"]!=model:raise ValueError("Identity mismatch")
        if metadata.get("retainDonorWindows"):
            from donor_profiles import check_inputs
            from reference_data import environment
            check_inputs(metadata["donor"],environment(HOME,compile_only=True)["archive"])
        check_package(source,model)
    with locked():
        folder=installation_folder(base)
        if not folder.exists():
            folder.mkdir()
        target=folder/model
        backup=folder/(".previous-"+model)
        ordinary_path(target, missing=True)
        ordinary_path(backup, missing=True)
        recovery = source == backup and reviewed is not None and ".recovery" in reviewed
        if backup.exists() and not recovery:
            raise ValueError("Use Build > Restore previous vehicle and choose Interrupted installation for "+model+".")
        with tempfile.TemporaryDirectory(dir=folder,prefix=".incoming-") as work:
            pending=Path(work)/model
            if source:
                meta=check_build(source)
                if meta["modelId"]!=model:raise ValueError("Identity mismatch")
                # Check the locked library even for direct callers without a Studio
                # report. Never allocate a second set of fragments for an oversized set.
                bound = (base/"multi-host.json").is_file()
                rows = list(discover(base)) if bound or reviewed is not None else []
                if reviewed is not None:
                    from .package_status import revision
                    current={r["modelId"]:revision(r) for r in rows}
                    current[".incoming"]=revision(meta)
                    if recovery:
                        current[".recovery"]=current[".incoming"]
                    if current!=reviewed:
                        raise ValueError("Package or library changed during review. Repeat preflight.")
                if bound:
                    from .startup import check_capacity
                    check_capacity(base, rows, source, meta)
                if recovery:
                    package_inventory(backup, meta)
                    if target.exists() and model not in current:
                        raise ValueError("Unrecognized installation folder. Keep its files and check the library.")
                    check_package(backup, model)
                    return _restore_interrupted(base, model, backup, target, pending, current)
                pending.mkdir()
                for key in [*meta["files"],"package.json","startup.body"]:
                    shutil.copyfile(source/key,pending/key)
                copied=check_build(pending)
                if copied != meta:
                    raise ValueError("Package changed during capacity check. Repeat preflight.")
                from native_preflight import check_package
                check_package(pending,model)
            if target.exists():target.rename(backup)
            try:
                if source:pending.rename(target)
                refresh(base)
            except Exception:
                if target.exists():target.rename(pending)
                if backup.exists():backup.rename(target)
                raise
            if backup.exists():shutil.rmtree(backup)

def refresh(base=None):
    base=base or HOME
    rows=list(discover(base))
    catalog = [dict(model=row["modelId"],hash=row["modelHash"],
                    name=row["identity"]["name"],version=row["identity"]["version"])
               for row in rows]
    records=[]
    for row in rows:
        meta=row["identity"]
        name=display_name(meta)
        records.append(row["modelId"]+"\t"+row["modelHash"]+"\t"+name[:100]+"\n")
    from .package_storage import runtime_data
    output=runtime_data(base)
    for folder in reversed((output,*output.parents)):
        if not folder.exists():
            ordinary_path(folder,missing=True)
            folder.mkdir()
    ordinary_path(output)
    catalog_path = output/"catalog.json"
    index_path = output/"addons.tsv"
    ordinary_path(catalog_path, missing=True)
    ordinary_path(index_path, missing=True)
    with tempfile.TemporaryDirectory(dir=output, prefix=".index-") as work:
        pending = Path(work)
        staged_catalog = pending/"catalog.json"
        staged_index = pending/"addons.tsv"
        save(staged_catalog, catalog)
        staged_index.write_text("".join(records),encoding="utf8")
        prior = pending/"prior.json"
        if catalog_path.exists():
            shutil.copyfile(catalog_path, prior)
        staged_catalog.replace(catalog_path)
        try:
            staged_index.replace(index_path)
        except OSError:
            if prior.exists():
                prior.replace(catalog_path)
            else:
                catalog_path.unlink()
            raise
    return rows
