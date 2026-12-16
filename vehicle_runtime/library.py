"""Private local installation catalog. Nothing here writes into a game directory."""
from project import *
from contextlib import contextmanager
import msvcrt

def check_build(path):
    item=load(path/"package.json")
    import handling_catalog
    handling_catalog.validate(item.get("handlingOverrides",{}),item.get("privateHandlingInfo",False))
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
        if digest(path/name)!=value:raise ValueError("Invalid resource: "+name)
    return item

def discover(base=None):
    base=base or HOME
    hashes=set()
    for path in (base/"Installed").glob("*/package.json"):
        if path.parent.name.startswith("."):continue
        row=check_build(path.parent)
        if path.parent.name!=row["modelId"]:raise ValueError("Invalid installation folder")
        if row["modelHash"] in hashes:raise ValueError("Duplicate installed vehicle identity")
        hashes.add(row["modelHash"])
        yield row

@contextmanager
def locked():
    with (HOME/"library.lock").open("a+b") as f:
        f.seek(0)
        msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        try:yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)

def publish(model,source=None,base=None):
    base=base or HOME
    folder=base/"Installed"
    if not re.fullmatch("[a-z][a-z0-9_]{1,47}",model):raise ValueError("Bad model ID")
    with locked():
        target=folder/model
        backup=folder/(".previous-"+model)
        if target.is_symlink() or target.resolve()!=target.absolute():raise ValueError("Linked vehicle package")
        if backup.exists():raise ValueError("Recover previous installation first: "+str(backup))
        with tempfile.TemporaryDirectory(dir=folder,prefix=".incoming-") as work:
            pending=Path(work)/model
            if source:
                meta=check_build(source)
                if meta["modelId"]!=model:raise ValueError("Identity mismatch")
                pending.mkdir()
                for key in [*meta["files"],"package.json","startup.body"]:
                    shutil.copyfile(source/key,pending/key)
                check_build(pending)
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
    save(base/"catalog.json",[dict(model=row["modelId"],hash=row["modelHash"],
        name=row["identity"]["name"],version=row["identity"]["version"]) for row in rows])
    records=[]
    for row in rows:
        meta=row["identity"]
        name=display_name(meta)
        records.append(row["modelId"]+"\t"+row["modelHash"]+"\t"+name[:100]+"\n")
    temp=base/"addons.tmp"
    temp.write_text("".join(records),encoding="utf8")
    temp.replace(base/"addons.tsv")
    return rows
