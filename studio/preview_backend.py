"""Keep Qt and PyOpenGL on one driver when using the software renderer."""
import ctypes
import os
from pathlib import Path


def primary_display():
    class DisplayDevice(ctypes.Structure):
        _fields_ = [
            ("size", ctypes.c_uint32), ("name", ctypes.c_wchar * 32),
            ("description", ctypes.c_wchar * 128), ("flags", ctypes.c_uint32),
            ("id", ctypes.c_wchar * 128), ("key", ctypes.c_wchar * 128),
        ]
    device = DisplayDevice()
    device.size = ctypes.sizeof(device)
    for index in range(32):
        if not ctypes.windll.user32.EnumDisplayDevicesW(None, index, ctypes.byref(device), 0):
            break
        if device.flags & 4:  # DISPLAY_DEVICE_PRIMARY_DEVICE
            return device.description
    return ""


def needs_software(explicit, adapter):
    # VBoxSVGA can report a valid context while corrupting the material pass.
    if explicit:
        return explicit.casefold() == "software"
    return adapter.casefold().startswith(("virtualbox graphics adapter", "microsoft basic display adapter"))


def configure():
    if os.name != "nt":
        return
    if not needs_software(os.environ.get("QT_OPENGL"), primary_display()):
        return
    import PySide6
    from PySide6.QtCore import QCoreApplication, Qt
    from OpenGL import platform
    path = Path(PySide6.__file__).parent / "opengl32sw.dll"
    if not path.is_file():
        return
    software = ctypes.WinDLL(str(path))
    software.wglGetCurrentContext.restype = ctypes.c_void_p
    platform.PLATFORM.GL = software
    platform.PLATFORM.GetCurrentContext = software.wglGetCurrentContext
    platform.GetCurrentContext = software.wglGetCurrentContext
    QCoreApplication.setAttribute(Qt.AA_UseSoftwareOpenGL)
