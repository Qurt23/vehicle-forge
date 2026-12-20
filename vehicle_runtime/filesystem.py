"""Identify the Windows volume capabilities used by native preparation."""
import ctypes
import os
from pathlib import Path

PERSISTENT_ACLS = 0x00000008
HARD_LINKS = 0x00400000


def volume_info(path):
    if os.name != "nt":
        return "", PERSISTENT_ACLS | HARD_LINKS
    path = Path(path).absolute()
    existing = next((p for p in (path, *path.parents) if p.exists()), None)
    if existing is None:
        raise ValueError("The selected drive is unavailable. Reconnect it and retry.")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    volume = ctypes.create_unicode_buffer(32768)
    if not kernel.GetVolumePathNameW(str(existing), volume, len(volume)):
        raise ctypes.WinError(ctypes.get_last_error())
    filesystem = ctypes.create_unicode_buffer(256)
    flags = ctypes.c_uint32()
    if not kernel.GetVolumeInformationW(volume.value, None, 0, None, None,
                                       ctypes.byref(flags), filesystem, len(filesystem)):
        raise ctypes.WinError(ctypes.get_last_error())
    return filesystem.value, flags.value


def require_build_volume(path):
    name, _ = volume_info(path)
    if name.upper() in ("FAT", "FAT32"):
        raise ValueError("The workspace uses FAT32, which cannot store large build files. Choose an NTFS or exFAT workspace in Settings.")


def require_shared_game_volume(path):
    name, flags = volume_info(path)
    if not flags & HARD_LINKS:
        raise ValueError(f"The original game files are on {name or 'a filesystem'} without hardlink support. The compact modded environment requires a game drive with Windows hardlinks (such as NTFS). Select an existing compatible installation on such a drive.")
