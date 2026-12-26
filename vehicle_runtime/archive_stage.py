"""Restart a private startup archive copy under the library lock.

Only the original/overlay single-file case is resumable. Shared game links
never enter this directory. A name alone is not proof of ownership.
"""
import hashlib
import json
import os
import shutil
import stat

from . import package_storage

PREFIX = ".prepare-vf-"
BLOCK = 1024**2


def folder(destination):
    token = hashlib.sha256(os.fsencode(destination.name)).hexdigest()[:24]
    return destination.parent/(PREFIX + token)


def marker(stage):
    return stage.with_name(stage.name + ".json")


def _identity(path):
    info = path.stat()
    return [info.st_dev, info.st_ino]


def _claim(src, dst):
    return dict(schema=1, source=_identity(src), size=src.stat().st_size,
                modified=src.stat().st_mtime_ns, stage=_identity(dst.parent), file=_identity(dst))


def remaining(src, destination):
    stage = folder(destination)
    if not stage.parent.exists():
        return src.stat().st_size
    package_storage.ordinary_path(stage, missing=True)
    receipt = marker(stage)
    package_storage.ordinary_path(receipt, missing=True)
    if not stage.exists() and not receipt.exists():
        return src.stat().st_size
    dst = stage/"packs.rpf"
    try:
        for path in (receipt, dst):
            package_storage.ordinary_path(path)
            info = path.stat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not info.st_ino:
                raise ValueError("Unexpected archive staging file")
        if (receipt.stat().st_size <= 2048 and list(stage.iterdir()) == [dst]
                and dst.stat().st_size <= src.stat().st_size
                and json.loads(receipt.read_text(encoding="ascii")) == _claim(src, dst)):
            return src.stat().st_size - dst.stat().st_size
    except (OSError, ValueError):
        pass
    raise ValueError(f"Unrecognized or changed preparation at {stage}. Keep its contents and check Runner setup.")


def copy_verified(src, dst):
    stage = dst.parent
    if not stage.name.startswith(PREFIX):
        return package_storage.copy_verified(src, dst)
    resume = dst.exists()
    if resume:
        package_storage.ordinary_path(dst)
        package_storage.ordinary_path(marker(stage))
        if (marker(stage).stat().st_size > 2048 or
                json.loads(marker(stage).read_text(encoding="ascii")) != _claim(src, dst)):
            raise ValueError("The preparation record changed. Check " + str(stage))
    with src.open("rb") as source, dst.open("r+b" if resume else "xb") as output:
        if resume:
            if not os.path.samestat(os.fstat(output.fileno()), dst.stat()) or os.fstat(output.fileno()).st_nlink != 1:
                raise ValueError("The private archive changed during recovery.")
            # A matching length or timestamp alone never authorizes reuse.
            while chunk := output.read(BLOCK):
                if source.read(len(chunk)) != chunk:
                    raise ValueError("Interrupted archive differs from the original. Check " + str(stage))
        else:
            with marker(stage).open("x", encoding="ascii") as receipt:
                json.dump(_claim(src, dst), receipt)
        shutil.copyfileobj(source, output, BLOCK)
    from project import digest
    if digest(src) != digest(dst):
        raise ValueError("Archive verification failed. Check free space and retry.")
