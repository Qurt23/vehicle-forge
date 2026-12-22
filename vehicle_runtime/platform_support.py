# SPDX-License-Identifier: GPL-3.0-only
"""Small platform helpers shared by Studio and the offline compiler."""
import os
from pathlib import Path
import subprocess
import sys

IS_WINDOWS = os.name == "nt"
IS_MACOS = sys.platform == "darwin"


def local_app_data():
    """Per-user application data root (LOCALAPPDATA on Windows, XDG data on Linux)."""
    if IS_WINDOWS:
        return Path(os.environ["LOCALAPPDATA"])
    value = os.environ.get("LOCALAPPDATA")
    if value:
        return Path(value)
    value = os.environ.get("XDG_DATA_HOME")
    if value:
        return Path(value)
    return Path.home() / ".local" / "share"


def roaming_app_data():
    """Per-user configuration root (APPDATA on Windows, XDG config on Linux)."""
    if IS_WINDOWS:
        return Path(os.environ["APPDATA"])
    value = os.environ.get("APPDATA")
    if value:
        return Path(value)
    value = os.environ.get("XDG_CONFIG_HOME")
    if value:
        return Path(value)
    return Path.home() / ".config"


def no_window_flags():
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


def binary_name(name):
    return name + (".exe" if IS_WINDOWS else "")


def find_tool(tools, name):
    """Prefer the host binary, but accept a Windows binary placed by older layouts/tests."""
    folder = Path(tools)
    native = folder / binary_name(name)
    if native.is_file():
        return native
    if IS_WINDOWS:
        return native
    fallback = folder / (name + ".exe")
    return fallback if fallback.is_file() else native


def open_path(target):
    """Open a file, folder or URL with the desktop's default handler."""
    value = str(target)
    if IS_WINDOWS:
        os.startfile(value)
        return
    command = ["open", value] if IS_MACOS else ["xdg-open", value]
    try:
        subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    except OSError as exc:
        raise ValueError(f"Cannot open {value}: {exc}") from exc


def tool_path(path):
    """Return the built tool path for this platform, accepting .exe fixtures on POSIX."""
    path = Path(path)
    if IS_WINDOWS:
        return path if path.suffix.lower() == ".exe" else path.with_name(path.name + ".exe")
    native = path.with_suffix("") if path.suffix.lower() == ".exe" else path
    legacy = path if path.suffix.lower() == ".exe" else path.with_name(path.name + ".exe")
    return native if native.is_file() else legacy
