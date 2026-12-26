"""Private wheel directory for the editor and its isolated children."""
from pathlib import Path
import os
import sys


def configure_site():
    if sys.argv[1:2] != ["--studio-site"]:
        return
    root = Path(os.environ["LOCALAPPDATA"]) / "VehicleForge" / "Studio"
    site = Path(sys.argv[2])
    if (site.resolve() != site or site.parent != root or not site.name.startswith("studio-")
            or not (site/".verified").is_file()):
        raise RuntimeError("The editor environment is missing. Reopen Start Vehicle Forge.cmd.")
    sys.path.insert(0, str(site))
    sys._forge_site = str(site)
    del sys.argv[1:3]


def child_options():
    from vehicle_runtime.platform_support import child_options as options
    return options()
