"""Install a verified experimental stream into the isolated archive only."""

from local_paths import ROUNDTRIP, isolated_archive, require_isolated
import argparse
import hashlib
import os
from metadata_control import ENTRY, STORED, zlib
from metadata_append import BASE_SHA, build
from metadata_relocate import relocate_banshee, append_in_original

def install(mode, prepared=None):
    from late_vehicle_package import add_dependency
    require_isolated()
    src, dst = isolated_archive()
    with src.open("rb") as f:
        f.seek(ENTRY)
        original = f.read(STORED)
        stock = zlib.decompress(original)
    if hashlib.sha256(stock).hexdigest() != BASE_SHA:
        raise ValueError("unexpected stock archive member")
    folder = ROUNDTRIP
    if mode == "stock":
        stream = original
    elif mode in ("trigger","trigger-first"):
        stream = prepared.read_bytes()
    else:
        stream = (folder / (mode + ".zlib")).read_bytes()
    candidate = stock if mode == "stock" else {"trigger-first": lambda b: add_dependency(b,True), "trigger": add_dependency, "inline": append_in_original, "relocated": relocate_banshee}[mode](stock)
    if len(stream) != STORED or zlib.decompress(stream) != candidate:
        raise ValueError("prepared candidate mismatch")
    with dst.open("r+b") as f:
        f.seek(ENTRY)
        old = f.read(STORED)
        body = zlib.decompress(old)
        if old != original and not any(body == fn(stock) for fn in (build, relocate_banshee, append_in_original, add_dependency, lambda b: add_dependency(b,True))):
            raise ValueError("unknown private archive input")
        try:
            f.seek(ENTRY)
            f.write(stream)
            f.flush()
            os.fsync(f.fileno())
            f.seek(ENTRY)
            if f.read(STORED) != stream:
                raise IOError("archive readback")
        except BaseException:
            f.seek(ENTRY)
            f.write(old)
            f.flush()
            os.fsync(f.fileno())
            raise

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("relocated", "inline", "stock"))
    install(parser.parse_args().mode)
