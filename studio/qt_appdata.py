"""Keep Qt's default cache under the existing Studio application identity."""
from pathlib import Path
import stat


def configure_identity():
    from PySide6.QtCore import QCoreApplication
    from PySide6.QtGui import QGuiApplication

    QCoreApplication.setApplicationName("VehicleForge")
    QGuiApplication.setApplicationDisplayName("Vehicle Forge")


def linked(path):
    info = path.lstat()
    return path.is_symlink() or bool(getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def migrate_shader_cache(home):
    """Move only known Qt shader cache folders, retaining conflicts and other files."""
    home = Path(home)
    legacy = home.parent/"Vehicle Forge"
    old_cache = legacy/"cache"
    new_cache = home/"cache"
    try:
        if not old_cache.is_dir() or linked(legacy) or linked(old_cache):
            return
        if linked(home):
            return
        new_cache.mkdir(exist_ok=True)
        if linked(new_cache):
            return
        for source in old_cache.glob("qtshadercache-*"):
            try:
                if not source.is_dir() or linked(source):
                    continue
                target = new_cache/source.name
                if not target.exists():
                    source.rename(target)
                    continue
                if not target.is_dir() or linked(target):
                    continue
                for file in source.iterdir():
                    if file.is_file() and not linked(file) and not (target/file.name).exists():
                        try:
                            file.rename(target/file.name)
                        except OSError:
                            # Cache files may still be open in an older Studio process.
                            continue
                source.rmdir()
            except OSError:
                continue
        for folder in (old_cache, legacy):
            try:
                folder.rmdir()
            except OSError:
                pass
    except OSError:
        # A cache migration is optional. Qt can regenerate missing shaders.
        pass
