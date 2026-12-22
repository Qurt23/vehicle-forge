"""Graphical Windows source launcher. Shares pins, store and probes with Start-Studio.ps1."""
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import sysconfig
import uuid

ROOT = Path(__file__).resolve().parent
STORE = ROOT / "build/studio-envs"
POINTER = STORE / "current"


def run(*args, timeout=180):
    try:
        result = subprocess.run(args, cwd=ROOT, stdin=subprocess.DEVNULL,
                                timeout=timeout, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired as exc:
        raise ValueError("This step stopped responding. Retry or select a verified offline package folder.") from exc
    if result.returncode:
        raise ValueError(result.stdout.decode(errors="replace")[-2400:] or "Python stopped unexpectedly.")


def check(python, lock):
    run(python, "-I", "tools/check_studio_env.py", lock)
    run(python, "-I", "-m", "pip", "--isolated", "check")


def install_components(python, lock, notify, offline=None):
    if offline is not None:
        notify("Verifying and installing local components…")
        source = ("--no-index", "--find-links", Path(offline).resolve().as_uri())
    else:
        notify("Downloading and verifying components from PyPI…")
        source = ("--index-url", "https://pypi.org/simple", "--timeout", "20", "--retries", "2")
    run(python, "-I", "-m", "pip", "--isolated", "--disable-pip-version-check", "install",
        "--no-input", "--only-binary=:all:", "--require-hashes", *source, "-r", lock, timeout=420)


def prepare(allow_download, notify, offline=None):
    if (sys.implementation.name != "cpython" or sys.version_info.releaselevel != "final"
            or sysconfig.get_platform() != "win-amd64" or sysconfig.get_config_var("Py_GIL_DISABLED")
            or sys.version_info[:2] not in [(3, v) for v in range(12, 16)]):
        raise ValueError("Install standard Python 3.12–3.15 for 64-bit Windows from python.org and try again.")
    lock = ROOT / f"studio/windows-runtime-py3{sys.version_info.minor}.lock"
    digest = hashlib.sha256(lock.read_bytes()).hexdigest().upper()
    paths = []
    if POINTER.is_file():
        value = POINTER.read_text().strip()
        if re.fullmatch("[0-9a-f]{32}", value):
            paths.append(STORE / value)
    paths.append(ROOT / ".venv")
    paths.extend(p.parent for p in STORE.glob("*/verified.lock")
                 if p.parent not in paths and re.fullmatch("[0-9a-f]{32}", p.parent.name))
    for folder in paths:
        python = folder / "Scripts/python.exe"
        if not python.is_file():
            continue
        try:
            if folder.parent == STORE and (folder/"verified.lock").read_text().strip().upper() != digest:
                continue
            check(python, lock)
            return python
        except (OSError, ValueError):
            continue
    if not allow_download and offline is None:
        return None
    target = STORE / uuid.uuid4().hex
    target.mkdir(parents=True)
    python = target/"Scripts/python.exe"
    notify("Creating a private Python environment…")
    run(sys.executable, "-I", "-m", "venv", target)
    install_components(python, lock, notify, offline)
    notify("Checking graphics and application components…")
    check(python, lock)
    (target/"verified.lock").write_text(digest)
    pending = target.with_suffix(".tmp")
    pending.write_text(target.name)
    pending.replace(POINTER)
    return python


def main():
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog
    from queue import SimpleQueue
    from threading import Thread
    root = tk.Tk()
    root.title("Vehicle Forge")
    root.configure(background="#18212b", padx=24, pady=24)
    root.resizable(False, False)
    root.iconbitmap(str(ROOT/"assets/branding/app.ico"))
    status = tk.StringVar(value="Checking installed components…")
    tk.Label(root, text="Vehicle Forge Studio", font=("Segoe UI", 15, "bold"),
             bg="#18212b", fg="#62e2c6").pack(anchor="w")
    tk.Label(root, textvariable=status, font=("Segoe UI", 10), wraplength=404, justify="left",
             bg="#18212b", fg="#e5edf5").pack(anchor="w", pady=12)
    meter = ttk.Progressbar(root, mode="indeterminate", length=408)
    meter.pack()
    meter.start()
    results = SimpleQueue()

    def worker(approved=False, offline=None):
        try:
            python = prepare(approved, results.put, offline)
            if python is None:
                results.put(None)
                return
            results.put("Opening Studio…")
            child = subprocess.Popen([python, "-s", "studio/main.py"], cwd=ROOT,
                                     creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                if child.wait(timeout=2):
                    raise ValueError("Studio could not start. Check Microsoft Visual C++ x64 and your graphics drivers.")
            except subprocess.TimeoutExpired:
                pass
            results.put(True)
        except Exception as exc:
            results.put(exc)

    actions = tk.Frame(root, bg="#18212b")

    def start(approved=False, offline=None):
        actions.pack_forget()
        status.set("Checking installed components…")
        meter.start()
        Thread(target=worker, args=(approved, offline), daemon=True).start()

    def choose():
        path = filedialog.askdirectory(title="Choose the folder containing Studio wheels", parent=root)
        if path:
            start(offline=path)

    ttk.Button(actions, text="Download from PyPI", command=lambda:start(True)).pack(side="left")
    ttk.Button(actions, text="Use local packages…", command=choose).pack(side="left", padx=8)
    ttk.Button(actions, text="Cancel", command=root.destroy).pack(side="left")

    def poll():
        while not results.empty():
            result = results.get()
            if isinstance(result, str):
                status.set(result)
            elif result is True:
                root.destroy()
                return
            elif result is None:
                meter.stop()
                status.set("Install Studio components in this folder. Choose a download or a local folder "
                           "of Python wheels. Both options verify package hashes and leave system Python unchanged.")
                actions.pack(anchor="w", pady=(16, 0))
            elif messagebox.askretrycancel("Studio setup",
                    "Check write access, available space and your connection.\n\n"+str(result), parent=root):
                start()
            else:
                root.destroy()
                return
        root.after(100, poll)

    Thread(target=worker, daemon=True).start()
    root.after(100, poll)
    root.mainloop()


if __name__ == "__main__":
    main()
