"""Validate installed runtime pins and import native modules before switching Studio."""
from importlib.metadata import version
from pathlib import Path
import sys


def check(lock):
    for line in lock.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, pin = line.split()[0].split("==")
        if version(name) != pin:
            raise ValueError(f"{name}: installed {version(name)}, expected {pin}")
    import numpy, mmh3, zstandard, zopfli.zlib, shiboken6
    from PIL import Image
    from OpenGL import GL
    from PySide6 import QtWidgets, QtOpenGLWidgets


if __name__ == "__main__":
    try:
        check(Path(sys.argv[1]))
    except Exception as exc:
        print(f"Studio dependency mismatch: {exc}")
        sys.exit(1)
