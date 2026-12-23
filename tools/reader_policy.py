"""One gate for Studio, dropped files and command-line conversion."""
import os
from pathlib import Path

REVISION = "485d56bec00262ed7fa472261cce7bbc6202b96e"
REASON = "External CodeWalker acquisition and execution are disabled."
BUILTIN = ("The built-in reader handles supported, unencrypted Legacy and Enhanced vehicles. "
           "If files are missing, extract the complete source ZIP again.")


def included():
    from gta5_reader import read_vehicle
    return "Built in" if callable(read_vehicle) else ""


def archive_status():
    tar = Path(os.environ.get("SystemRoot", ""))/"System32/tar.exe"
    return ("ZIP, folders and OPEN archives have built-in scanning. " +
            ("Windows tar is present. For unsupported RAR files select the extracted folder."
             if tar.is_file() else "Extract RAR files first and select the folder."))


def permitted():
    # Upstream Readme_Src.txt restricts the reviewed revision to educational use.
    # No general permission for automatic acquisition or use has been established.
    return False


def available():
    return ""


def reader_command():
    raise PermissionError(REASON)
