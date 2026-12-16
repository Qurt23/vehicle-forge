"""Install only verified local integration files. The host executable is never replaced."""
import os
import shutil
import tempfile
from pathlib import Path
from . import runners
from .library import locked
from project import digest, load, save


def _copy(source, target, expected):
    target.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=target.parent)
    os.close(fd)
    try:
        shutil.copyfile(source,tmp)
        if digest(Path(tmp))!=expected:
            raise ValueError(f"Component integrity error for {target.name}")
        os.replace(tmp,target)
    finally:
        Path(tmp).unlink(missing_ok=True)


def _paths(folder):
    for name in runners.COMPONENTS:
        path=folder/name
        if path.resolve()!=path or (path.exists() and (not path.is_file() or path.stat().st_nlink!=1)):
            raise ValueError(f"Unsafe component path {path}")
        yield name,path


def change(key, *, restore=False):
    from .reference_host import idle
    if key==runners.REFERENCE:
        raise ValueError("Reference integration is protected")
    with locked():
        exe=runners.executable(key).resolve(strict=True)
        fingerprint=digest(exe)
        if fingerprint not in runners.HOSTS:
            raise ValueError("Unknown executable")
        reference=runners.executable(runners.REFERENCE).resolve(strict=True)
        if exe.parent==reference.parent:
            raise ValueError("Reference folder is protected")
        idle({"process":exe.name})
        root=runners.directory(key)/"Backups"
        root.mkdir(exist_ok=True)
        if root.resolve()!=root:raise ValueError("Unsafe backup folder")
        pointer=root/"latest.json"
        if restore:
            source=root/load(pointer)["directory"]
            if source.resolve()!=source or source.parent!=root:raise ValueError("Invalid backup")
            meta=load(source/"backup.json")
            if meta["host"]!=fingerprint:raise ValueError("Runner has changed since backup")
            desired=meta["files"]
        else:
            source=reference.parent
            desired=runners.COMPONENTS
        files=dict(_paths(exe.parent))
        before={k:digest(f) if f.exists() else None for k,f in files.items()}
        for name in files:
            if desired[name] is not None and digest(source/name)!=desired[name]:
                raise ValueError("Missing or incompatible source component "+name)
        if desired==before:return "Already verified"
        backup=Path(tempfile.mkdtemp(dir=root,prefix="integration-"))
        for name,path in files.items():
            if before[name] is not None:_copy(path,backup/name,before[name])
        save(backup/"backup.json",dict(host=fingerprint,files=before))
        changed=[]
        try:
            idle({"process":exe.name})
            for name,path in files.items():
                if before[name]==desired[name]:continue
                if desired[name] is None:path.unlink()
                else:_copy(source/name,path,desired[name])
                changed.append(name)
            save(pointer,dict(directory=backup.name))
        except Exception:
            for name in reversed(changed):
                if before[name] is None:files[name].unlink(missing_ok=True)
                else:_copy(backup/name,files[name],before[name])
            raise
        return str(backup)
