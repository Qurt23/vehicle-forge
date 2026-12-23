"""Display a useful startup error even when the private interpreter has no console."""
import ctypes
from pathlib import Path
import runpy
import sys
import traceback


def main():
    try:
        # Keep the regular entrypoint's worker and resource paths intact.
        sys.argv = [str(Path(__file__).with_name("main.py"))]
        runpy.run_module("main", run_name="__main__", alter_sys=True)
    except Exception:
        import os
        log = Path(os.environ["LOCALAPPDATA"]) / "VehicleForge" / "startup-error.txt"
        message = "Studio could not start. Extract the complete ZIP into a new folder."
        try:
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_text(traceback.format_exc(), encoding="utf-8")
            message += "\nLocal details: " + str(log)
        except OSError:
            pass
        ctypes.windll.user32.MessageBoxW(None, message, "Vehicle Forge", 16)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
