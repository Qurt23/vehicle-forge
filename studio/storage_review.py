"""Read-only workspace inventory and explicit, content-checked cache cleanup."""
from collections import Counter, defaultdict
import hashlib
import os
from pathlib import Path
import re
import stat
import zlib

import workspace_paths
from vehicle_runtime import library, package_storage


def _group(parts):
    if (parts[0] == "Installed" or parts[0] == "Builds" and len(parts) > 1
            and parts[1].startswith(".vf-installed-") or
            parts[0] in ("Runners", "RunnerSessions") and "Installed" in parts):
        return "backups" if ".history" in parts else "installed"
    if (parts[0] == "Jobs" or any(part.startswith((".prepare-", ".vf-copy-", ".vf-build-",
            ".incoming-", ".compress-")) for part in parts)):
        return "temporary"
    if parts[0] in ("GameEnvironments", "RunnerBuilds", "Runners", "RunnerSessions"):
        return "runners"
    if parts[0] == "Builds":
        return "generated"
    if parts[0] in ("VISE", "Compiler", "RunnerSources", "Studio"):
        return "dependencies"
    if parts[0] == "Projects":
        return "projects"
    return "other"


def _regular(info):
    return not (stat.S_ISLNK(info.st_mode) or
                getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def _cache_file(path):
    """Only self-verifying generated startup streams, never shader or session caches."""
    from metadata_control import PLAIN, STORED
    if not re.fullmatch(r"[a-f0-9]{64}\.deflate", path.name):
        return None
    package_storage.ordinary_path(path)
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size != STORED:
        return None
    packed = path.read_bytes()
    decoder = zlib.decompressobj()
    try:
        body = decoder.decompress(packed, PLAIN*2 + 1)
    except zlib.error:
        return None
    if not decoder.eof or decoder.unused_data or hashlib.sha256(body).hexdigest() != path.stem:
        return None
    return (info.st_dev, info.st_ino, info.st_mtime_ns, info.st_size, hashlib.sha256(packed).digest())


def inventory(home, compare=False):
    root = workspace_paths.root(home)
    package_storage.ordinary_path(root)
    totals = Counter()
    candidates = {}
    archives = defaultdict(list)
    pending = [root]
    seen = set()
    while pending:
        for path in pending.pop().iterdir():
            info = path.lstat()
            if not _regular(info):
                totals["links"] += 1
                continue
            if stat.S_ISDIR(info.st_mode):
                pending.append(path)
                continue
            if not stat.S_ISREG(info.st_mode):
                continue
            if info.st_nlink > 1:
                identity = info.st_dev, info.st_ino
                if identity in seen:
                    continue
                seen.add(identity)
                totals["shared"] += info.st_size
                continue
            parts = path.relative_to(root).parts
            totals["total"] += info.st_size
            totals[_group(parts)] += info.st_size
            if len(parts) == 2 and parts[0] == "Compression":
                signature = _cache_file(path)
                if signature:
                    candidates[path.name] = signature
                    totals["removable"] += info.st_size
            if len(parts) == 3 and parts[0] == "GameEnvironments" and path.name == "packs.rpf":
                archives[info.st_size].append(path)
                totals["archives"] += 1
    if compare:
        from project import digest
        for paths in archives.values():
            if len(paths) > 1:
                totals["duplicates"] += len(paths) - len({digest(path) for path in paths})
    return root, totals, candidates


def clear(home, root, candidates):
    """Only act on the approved preview, rechecking path, identity and content."""
    removed = 0
    with library.locked():
        if workspace_paths.root(home) != root:
            raise ValueError("Workspace changed. Review storage again.")
        for name, signature in candidates.items():
            if not re.fullmatch(r"[a-f0-9]{64}\.deflate", name) or not signature:
                raise ValueError("Check the cache preview and try again.")
            path = root/"Compression"/name
            try:
                if _cache_file(path) != signature:
                    continue
                path.unlink()
                removed += signature[3]
            except FileNotFoundError:
                continue
    return removed


def _size(size):
    return f"{size/1024**2:,.2f} MiB" if size < 1024**3 else f"{size/1024**3:,.2f} GiB"


def show_review(parent, home):
    from PySide6.QtCore import QThread, Qt
    from PySide6.QtWidgets import QDialog, QVBoxLayout, QDialogButtonBox, QMessageBox, QPlainTextEdit

    class Task(QThread):
        def run(self):
            try:
                self.result = self.work()
            except Exception as exc:
                self.error = str(exc) or type(exc).__name__

    class Review(QDialog):
        def __init__(self):
            super().__init__(parent)
            self.setWindowTitle("Workspace storage")
            self.resize(540, 470)
            layout = QVBoxLayout(self)
            self.details = QPlainTextEdit(readOnly=True)
            self.details.setAccessibleName("Workspace usage and cleanup preview")
            layout.addWidget(self.details)
            self.buttons = QDialogButtonBox(QDialogButtonBox.Close)
            self.buttons.rejected.connect(self.reject)
            layout.addWidget(self.buttons)
            self.compare = self.buttons.addButton("Compare archives", QDialogButtonBox.ActionRole)
            self.compare.clicked.connect(lambda: self.scan(compare=True))
            self.clean = self.buttons.addButton("Clear cache…", QDialogButtonBox.ActionRole)
            self.clean.clicked.connect(self.confirm)
            self.task = Task(self)
            self.task.finished.connect(self.finished_scan)
            self.scan()

        def reject(self):
            if not self.task.isRunning():
                super().reject()

        def scan(self, compare=False, remove=False):
            self.buttons.setEnabled(False)
            self.details.setPlainText("Checking workspace files…")
            def work():
                removed = clear(home, self.root, self.candidates) if remove else None
                return (*inventory(home, compare), compare, removed)
            self.task.error = None
            self.task.work = work
            self.task.start()

        def finished_scan(self):
            self.buttons.setEnabled(True)
            self.clean.setEnabled(False)
            self.compare.setEnabled(False)
            if self.task.error:
                self.details.setPlainText(self.task.error)
                return
            self.root, sizes, self.candidates, compared, removed = self.task.result
            lines = [str(self.root), "", "Workspace files   " + _size(sizes["total"])]
            for name, key in (("Projects", "projects"), ("Installed vehicles", "installed"),
                              ("Previous versions", "backups"), ("Generated vehicles", "generated"),
                              ("Runner environments and sessions", "runners"),
                              ("Dependencies", "dependencies"), ("Temporary files and jobs", "temporary"),
                              ("Other workspace files", "other")):
                lines.append(f"{name}   {_size(sizes[key])}")
            lines += ["", "File sizes exclude external locations, links and shared files.",
                      f"Private archives   {sizes['archives']}"]
            if compared:
                lines.append(f"Identical archive copies   {sizes['duplicates']}   (kept separate for writes)")
            lines += ["", f"Rebuildable startup cache   {_size(sizes['removable'])}",
                      "Projects, versions, game files, saves and shader caches are kept."]
            if removed is not None:
                lines.append("Cleared   " + _size(removed))
            self.details.setPlainText("\n".join(lines))
            self.clean.setEnabled(bool(self.candidates))
            self.compare.setEnabled(sizes["archives"] > 1 and not compared)

        def confirm(self):
            answer = QMessageBox(self)
            answer.setWindowTitle("Clear startup cache")
            answer.setTextFormat(Qt.PlainText)
            amount = sum(value[3] for value in self.candidates.values())
            answer.setText(f"Remove {len(self.candidates)} verified startup cache files "
                           f"(about {_size(amount)})? Rebuilding them may slow the next preparation.")
            answer.setDetailedText("\n".join(str(self.root/"Compression"/n) for n in self.candidates))
            answer.setStandardButtons(QMessageBox.Yes | QMessageBox.Cancel)
            answer.setDefaultButton(QMessageBox.Cancel)
            if answer.exec() == QMessageBox.Yes:
                self.scan(remove=True)

    Review().exec()
