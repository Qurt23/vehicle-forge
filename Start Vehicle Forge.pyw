"""Compatibility entry for shortcuts from older source previews."""
import os
from pathlib import Path


def main():
    os.startfile(Path(__file__).with_name("Start Vehicle Forge.cmd"))


if __name__ == "__main__":
    main()
