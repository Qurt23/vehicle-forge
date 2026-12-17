"""Preserve private runner output before a harness restarts the launcher."""
import shutil


def archive_runner_output(bin_dir, archive, launcher):
    logs = bin_dir.parent / "logs"
    result = {"privateLogs": str(archive), "archivedFiles": []}
    for path in (logs / "play.log", logs / "play.log.err", bin_dir / "vise.log"):
        try:
            shutil.copyfile(path, archive / path.name)
        except FileNotFoundError:
            continue
        result["archivedFiles"].append(path.name)
    if launcher is not None and launcher.poll() is not None:
        result["launcherExitCodeHex"] = f"0x{launcher.returncode & 0xffffffff:08x}"
    return result
