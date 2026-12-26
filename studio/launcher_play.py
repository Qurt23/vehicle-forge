"""Isolated, headless Play command for a reviewed Vehicle Forge launcher link."""
import base64
import ctypes
from pathlib import Path
import sys

if __name__ == "__main__":
    if sys.platform != "win32":
        raise SystemExit("Native runner operations require Windows.")
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from launch_site import configure_site
        configure_site()
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from runtime_terms import require_accepted
        require_accepted()
        from vehicle_runtime.launcher_link import play
        if sys.argv[1:2] == ["--managed"]:
            from vehicle_runtime.launcher_link import managed_play
            if len(sys.argv) != 4:
                raise ValueError("Create a new Play shortcut in Runner setup.")
            raise SystemExit(managed_play(*sys.argv[2:]))
        options = [base64.b64decode(arg[1:], validate=True).decode("utf8") for arg in sys.argv[3:]]
        raise SystemExit(play(*sys.argv[1:3], *options))
    except Exception as exc:
        ctypes.windll.user32.MessageBoxW(None, str(exc) + "\nCheck the workspace and runner in Studio.",
                                         "Vehicle Forge", 16)
        raise SystemExit(1)
