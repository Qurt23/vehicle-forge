"""Prepare an independent title directory for the existing ABI-1 binding."""
from pathlib import Path
import tempfile
import stat

import workspace_paths
from project import digest
from . import runners, library
from .package_storage import scan, check_folder, copy_verified
from .reference_host import idle
from .startup import original


def source_title(home):
    archive = Path(runners.environment(home)["archive"])
    from reference_data import settings
    from project import load
    title = Path(load(settings(home))["title"]) if settings(home).is_file() else archive.parent/"game_scarlett_master.exe"
    if title.parent.resolve()!=archive.parent.resolve():
        raise ValueError("The prepared title and archive are in different folders. Rescan GameData.")
    library.ordinary_path(title)
    if digest(title) != runners.TITLE:
        raise ValueError("Select the compatible game installation in Game Data & Resources.")
    for name in ("packs.rpf","levels.rpf"):
        library.ordinary_path(title.parent/name)
        if not (title.parent/name).is_file():
            raise ValueError("Missing game resource: "+name)
    return title


def plan(home, key):
    title = source_title(home)
    root = workspace_paths.root(home)
    runners.directory(key)  # Validate the profile identifier before using it as a folder.
    destination = root/"GameEnvironments"/key
    if destination.is_relative_to(title.parent) or title.parent.is_relative_to(destination):
        raise ValueError("Choose a workspace outside the game installation.")
    info = runners.inspect(key,display=True)
    if key == runners.REFERENCE or info["abi"] != 1 or info["pairing_status"] != "verified":
        raise ValueError("Prepare a verified ABI-1 runner and Vise Forge components first.")
    if info["dependency_status"] not in ("available","no-profile"):
        raise ValueError("Restore the runner runtime dependencies first.")
    if (runners.directory(key)/"multi-host.json").exists():
        runners.require(key)
        return title,destination,0
    original({"archive":str(title.parent/"packs.rpf")})
    files=list(scan(title.parent,Path(".")))
    required=sum(info[0] for _,_,info in files if info)
    return title,destination,0 if destination.exists() else required


def ensure_idle(key):
    for process in ("vodka.exe","larp.exe","game_scarlett_master.exe",runners.executable(key).name):
        idle({"process":process})


def prepare(home,key,progress=lambda message: None):
    with library.locked():
        title,destination,required=plan(home,key)
        ensure_idle(key)
        if (runners.directory(key)/"multi-host.json").exists():
            return
        library.ordinary_path(destination.parent,missing=True)
        destination.parent.mkdir(exist_ok=True)
        check_folder(destination.parent,write=True,required=required)
        if destination.exists():
            # Reuse an interrupted, fully published copy only after comparison.
            library.ordinary_path(destination)
            source_files=list(scan(title.parent,Path(".")))
            expected={rel for _,rel,_ in source_files}
            actual={rel for _,rel,_ in scan(destination,Path("."))}
            if expected!=actual:
                raise ValueError("Existing game copy is incomplete or contains additional files. Select an isolated copy in Advanced or another workspace.")
            for src,rel,info in source_files:
                if info is not None:
                    dst=destination/rel
                    library.ordinary_path(dst)
                    if dst.stat().st_nlink!=1 or digest(src)!=digest(dst):
                        raise ValueError("The previous game copy differs from the original. Select an existing isolated installation in Advanced or choose another workspace.")
            original({"archive":str(destination/"packs.rpf")})
        else:
            with tempfile.TemporaryDirectory(prefix=".prepare-",dir=destination.parent) as temp:
                stage=Path(temp)/"title"
                stage.mkdir()
                inventory=list(scan(title.parent,Path(".")))
                total=sum(info[0] for _,_,info in inventory if info)
                done=0
                for src,rel,info in inventory:
                    dst=stage/rel
                    if info is None:
                        dst.mkdir(parents=True,exist_ok=True)
                    else:
                        progress(f"{done/1024**3:.2f} / {total/1024**3:.2f} GiB verified · {rel}")
                        copy_verified(src,dst)
                        done+=info[0]
                        if dst.stat().st_nlink!=1:
                            raise ValueError("Game copy is not independent.")
                if inventory!=list(scan(title.parent,Path("."))):
                    raise ValueError("The game installation changed while copying. Close other tools and retry.")
                original({"archive":str(stage/"packs.rpf")})
                ensure_idle(key)
                stage.rename(destination)
        ensure_idle(key)
        archive=destination/"packs.rpf"
        runners.isolated_archive(archive,title.parent/"packs.rpf")
        archive.chmod(archive.stat().st_mode | stat.S_IWRITE)
        with archive.open("r+b"):
            pass
        progress("Verifying and binding the isolated environment")
        runners.configure(key,destination/title.name)
