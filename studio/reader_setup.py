"""On-demand setup of the optional OPEN mod reader, using the documented revision."""
from pathlib import Path
import shutil
import subprocess
import tempfile
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QVBoxLayout
from activity import read_task
from workspace import text, button

ROOT = Path(__file__).resolve().parents[1]
PIN = "485d56bec00262ed7fa472261cce7bbc6202b96e"
READER = ROOT/"tools/gta5/bin/Release/net8.0/Read.dll"


def run(*args, cwd=ROOT):
    result = subprocess.run(args, cwd=cwd, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                            timeout=480, encoding="utf-8", errors="replace")
    if result.returncode:
        raise ValueError("Reader setup failed. Check the network and installed tools.\n"+result.stdout[-3000:])
    return result.stdout.strip()


def build_reader(git, dotnet):
    # Private fresh checkout. Never execute code from a selected vehicle folder.
    with tempfile.TemporaryDirectory(prefix="vf-reader-", ignore_cleanup_errors=True) as stage:
        run(git, "init", "-q", stage)
        run(git, "fetch", "--depth=1", "https://github.com/dexyfex/CodeWalker.git", PIN, cwd=stage)
        if run(git, "rev-parse", "FETCH_HEAD", cwd=stage) != PIN:
            raise ValueError("Unexpected reader revision. Nothing was built.")
        run(git, "checkout", "--detach", PIN, cwd=stage)
        run(dotnet, "build", "tools/gta5/Read.csproj", "-c", "Release", "-p:CodeWalkerRoot="+stage)
    if not READER.is_file():
        raise ValueError("The reader build did not produce the required files.")


def ensure_reader(ui):
    from vehicle_runtime.portable import PORTABLE
    if PORTABLE:
        from portable_reader import ensure
        return ensure(ui)
    dotnet = shutil.which("dotnet")
    git = shutil.which("git")
    if dotnet and READER.is_file():
        return True
    dialog = QDialog(ui)
    dialog.setWindowTitle("Import GTA V vehicles")
    layout = QVBoxLayout(dialog)
    layout.addWidget(text("GTA V imports need an optional local reader. You can still open GLB and glTF files without it."))
    if not dotnet or not READER.is_file() and not git:
        if not dotnet:
            button(layout,"Get the .NET 8 SDK…",lambda:QDesktopServices.openUrl(
                QUrl("https://dotnet.microsoft.com/download/dotnet/8.0")))
        if not git and not READER.is_file():
            button(layout,"Get Git for Windows…",lambda:QDesktopServices.openUrl(
                QUrl("https://git-scm.com/download/win")))
        layout.addWidget(text("After installation, reopen Studio to detect the new tools."))
    else:
        layout.addWidget(text("Download the pinned CodeWalker source from GitHub and restore its .NET dependencies? Studio will build the reader locally. No vehicle files are uploaded."))
        button(layout, "Download and prepare reader", dialog.accept, True)
    button(layout,"Cancel",dialog.reject)
    dialog.resize(448, dialog.sizeHint().height())
    if not dialog.exec():
        return False
    read_task(ui,"Preparing the GTA V reader…",lambda:build_reader(git,dotnet))
    return True
