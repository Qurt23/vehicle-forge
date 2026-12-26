"""Local package discovery and optional session deployment."""
from pathlib import Path
import sys

_ROOT = Path(__file__).resolve().parents[1]
# The runtime uses top-level modules from these folders, with or without Studio.
for _folder in (".", "research", "compiler"):
    if str(_ROOT/_folder) not in sys.path:
        sys.path.insert(0, str(_ROOT/_folder))
