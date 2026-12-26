"""Connect a local runner without acquiring or changing its executable."""
import os
from pathlib import Path
import subprocess
import sys
import time

from PySide6.QtCore import Qt, QSignalBlocker, QTimer, Signal, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QInputDialog, QLabel, QMessageBox, QProgressBar, QPushButton,
    QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

import game_resources
import reference_data
import workspace_paths
from project import load
from resource_dialog import EXPORT_REQUIRED, Work
from runner_status import format_status, needs_player_setup, player_runtime_blocked, setup_blocker
from vehicle_runtime import library, runners
from vehicle_runtime.stock_player import LAYERED_NOTICE
from vehicle_runtime.platform_support import open_path, require_windows_runner
from vehicle_runtime.local_pairing import approval, RUNNER_PROFILES
from vehicle_runtime.runner_selection import (versions, description, preferred, version_hint,
    folder_candidates, preferred_in_folder, executable_architecture)
from workspace import button, text

SELECT, DATA, PREPARE, READY = range(4)
TITLES = ("Select runner", "Original game files", "Prepare runner", "Ready")
PREPARATION_TASKS = {
    "sources": "Runner identity",
    "tools": "Compatibility",
    "components": "VISE files",
    "host": "Runner startup support",
    "pair": "Integration and runtime verification",
    "environment": "Private game environment",
}
ERRORS = (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.CalledProcessError)


def resources(home, *, layered=False):
    """Reuse the active resource profile, including pre-profile reference indexes."""
    folder = ""
    try:
        data = game_resources.read(home)
        row = data["profiles"].get(data["active"], {})
        folder = row.get("directory", "")
        if not game_resources.cache_path(home).is_file():
            return folder, "Select your original game folder to prepare resources."
        env = reference_data.environment(home, layered=True) if layered else reference_data.environment(home)
        reference_data.handling_ready(home)
        archive = Path(env["archive"])
        if not archive.is_file() or len(set(reference_data.stock_ids(home))) != 327:
            raise ValueError("Game files or stock index unavailable. Reconnect the drive or rescan the original game files.")
        return folder or str(archive.parent), ""
    except ERRORS as exc:
        return folder, str(exc)


def game_location(row, previous=""):
    """Suggest only a matching launcher reference. A hint never grants read access."""
    from vehicle_runtime.launcher_link import stock_path, config_path, original
    from vehicle_runtime.library import ordinary_path
    try:
        if previous and Path(previous).is_absolute() and Path(previous).is_dir():
            return Path(previous)
        if not row or not row.get("profile_id"):
            return None
        exe=Path(row["path"])
        stock=stock_path(exe) or exe
        if row["profile_id"].startswith("lmb-"):
            import tomllib
            config=stock.parent.parent/"lmb.toml"
            if config.is_file():
                ordinary_path(config)
                game=Path(tomllib.loads(config.read_text(encoding="utf-8-sig"))["meta"]["game_dir"])
            else:
                hint=config.with_name("game-dir.txt")
                ordinary_path(hint)
                if hint.stat().st_size > 8192:
                    return None
                game=Path(hint.read_text(encoding="utf-8-sig").strip())
        else:
            local=stock.parent/"launcher-config.json"
            config=local if local.is_file() else config_path(exe)
            ordinary_path(config)
            paths=load(config)["paths"]
            target=Path(paths["larpExe"])
            if not target.is_absolute() or original(target).resolve(strict=True)!=stock.resolve(strict=True):
                return None
            game=Path(paths["gameDir"])
        if not game.is_absolute():
            return None
        if game.suffix.lower()==".exe" and game.is_file():
            game=game.parent
        if game.is_dir():
            return game
    except ERRORS:
        pass
    return None


def deployment_error(folder):
    """Resource reading is independent of the writable native game environment."""
    if not folder:
        return ""
    from vehicle_runtime.filesystem import require_shared_game_volume
    try:
        require_shared_game_volume(folder)
    except (OSError,ValueError) as exc:
        return str(exc)
    return ""


def matching_components(info, rows):
    """Match the entire set against the destination host's approval."""
    for candidate in rows.values():
        if candidate["pairing_status"] != "verified":
            continue
        folder = Path(candidate["path"]).parent
        files = {name: folder/name for name in runners.COMPONENTS}
        try:
            _, missing = runners.component_pair(info["sha256"], files, Path(info["path"]))
        except ERRORS:
            continue
        if not missing:
            return folder
    return None


def task_for(info, bound):
    """Order fixes by dependency. A display result never authorizes launch."""
    if not runners.supports_startup(info):
        return "source"
    if info["pairing_status"] != "verified":
        return "repair"
    if info["dependency_status"] == "missing":
        return "runtime"
    if info["dependency_status"] == "unavailable":
        return "check"
    if not bound:
        return "bind"
    return "check" if info["error"] else "ready"


def check_build_tools(parent, *, needs_inputs=True, encoder_only=False):
    from system_page import offer_compiler
    return offer_compiler(parent)

class PathLabel(QLabel):
    def __init__(self, value):
        super().__init__()
        self.setTextFormat(Qt.PlainText)
        self.setToolTip(str(value))
        self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.setText(self.fontMetrics().elidedText(self.toolTip(),Qt.ElideMiddle,self.width()))


class RunnerSetup(QDialog):
    preparation_progress = Signal(str)
    def __init__(self, studio, home, *, automatic=False):
        require_windows_runner()
        super().__init__(studio)
        self.studio, self.home = studio, home
        self.automatic = automatic
        self.auto_pending = False
        try:
            self.manual = runners.saved_target(studio.runner_key)
        except ERRORS:
            self.manual = None
        self.page = SELECT
        self.rows = {}
        self.worker = None
        self.setWindowTitle("Runner setup")
        self.setStyleSheet("""
            QFrame#summary {border:0}
            QPushButton#more {background:transparent;text-align:left;border:0;color:#a8bec8;padding-left:0}
            QPushButton#more:hover {color:#81e7cd}
            QLabel#hint {color:#ffc480}
        """)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24,16,24,16)
        outer.setSpacing(12)
        bar = QHBoxLayout()
        bar.setSpacing(5)
        outer.addLayout(bar)
        self.steps = []
        for i, caption in enumerate(("Runner","Game files","Prepare","Ready")):
            label = QLabel(f"{i+1}   {caption}")
            label.setAlignment(Qt.AlignCenter)
            bar.addWidget(label,1)
            self.steps.append(label)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        outer.addWidget(self.scroll,1)
        body = QWidget()
        self.scroll.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0,0,10,0)
        layout.setSpacing(8)
        self.heading = QLabel()
        self.heading.setObjectName("hero")
        layout.addWidget(self.heading)
        self.hint = text("")
        layout.addWidget(self.hint)
        self.picker = QWidget()
        layout.addWidget(self.picker)
        form = QGridLayout(self.picker)
        form.setContentsMargins(0,2,0,2)
        form.setColumnStretch(1,1)
        self.combo = QComboBox()
        self.combo.setObjectName("runnerProfile")
        self.combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo.setMinimumContentsLength(12)
        form.addWidget(text("Installation"),0,0)
        form.addWidget(self.combo,0,1)
        actions = QHBoxLayout()
        form.addLayout(actions,2,0,1,2)
        self.preparation_chain = False
        self.completed_tasks = set()
        self.vise_cancel = None
        self.browse = button(actions,"Select runner folder…",self.browse_folder)
        self.scan_again=button(actions,"Rescan",self.rescan)

        actions.addStretch()

        self.card = QFrame()
        self.card.setObjectName("summary")
        self.grid = QGridLayout(self.card)
        self.grid.setContentsMargins(15,12,15,12)
        self.grid.setColumnStretch(1,1)
        layout.addWidget(self.card)
        self.warning = text("")
        self.warning.setObjectName("hint")
        layout.addWidget(self.warning)
        self.resource_controls=QWidget()
        resource_actions=QVBoxLayout(self.resource_controls)
        resource_actions.setContentsMargins(0,0,0,0)
        self.resource_status=text("")
        resource_actions.addWidget(self.resource_status)
        from resource_dialog import authorization_control
        self.permission_controls = QWidget()
        permissions = QVBoxLayout(self.permission_controls)
        permissions.setContentsMargins(0,0,0,0)
        resource_actions.addWidget(self.permission_controls)
        self.authorization = authorization_control(self, permissions)
        self.authorization.toggled.connect(self.resume_authorized)
        self.resource_choose=button(resource_actions,"Select different game folder…",self.choose_original)
        self.resource_manual=button(resource_actions,"Select existing META/XML file…",self.choose_manual_xml)
        self.resource_alternate = button(resource_actions, "", self.open_alternate)
        self.resource_details=button(resource_actions,"Resource diagnostics",self.show_resource_diagnostics)
        self.resource_controls.hide()
        layout.addWidget(self.resource_controls)
        self.requested_folder=""
        self.resource_notes=""
        self.resource_result=""
        self.choosing_resources = False
        self.accept_version = button(layout,"Use detected version",self.accept_detected)
        self.use_pair = button(layout,"Use verified installation",self.select_pair)
        self.shortcut = button(layout, "Save Play shortcut…", self.save_shortcut)
        self.shortcut.setToolTip("Start this installation with add-ons while Studio is closed. Original Play stays unchanged.")
        self.more = button(layout,"Advanced options",self.toggle)

        self.more.setObjectName("more")
        self.advanced = QWidget()
        layout.addWidget(self.advanced)
        grid = QGridLayout(self.advanced)
        grid.setContentsMargins(0,0,0,0)
        self.maintenance = {}
        for i,(action, title) in enumerate((
                ("open","Open runner folder"), ("edit","Edit profile"), ("remove","Remove profile"),
                ("check","Diagnostics"), ("restore","Restore backup"))):
            control = QPushButton(title)
            control.clicked.connect(lambda _,a=action:self.manage(a))
            self.maintenance[action] = control
            grid.addWidget(control,i//2,i%2)
        self.alternate = QPushButton()
        self.alternate.clicked.connect(self.open_alternate)
        grid.addWidget(self.alternate,3,0,1,2)
        self.switch_shared = QPushButton("Prepare compact modded environment…")
        self.switch_shared.clicked.connect(lambda:self.prepare_environment(replace=True))
        grid.addWidget(self.switch_shared,7,0,1,2)
        self.manual_binding = QPushButton("Use existing modded environment…")
        self.manual_binding.clicked.connect(self.bind_existing)
        grid.addWidget(self.manual_binding,6,0,1,2)
        self.preparation_progress.connect(self.show_operation)
        self.advanced.hide()
        self.details = text("")
        self.details.setTextInteractionFlags(Qt.TextSelectableByMouse)
        grid.addWidget(self.details,5,0,1,2)
        button(grid,"Quick start guide",lambda:self.studio.guide())
        if automatic:
            for label in self.steps:label.hide()
            self.scan_again.hide()
        layout.addStretch()
        self.progress = QProgressBar()
        self.progress.setRange(0,len(PREPARATION_TASKS))
        self.progress.setTextVisible(True)
        self.progress.setFormat("%p%")
        self.progress.setMinimumHeight(20)
        self.progress_panel = QWidget()
        progress_layout = QVBoxLayout(self.progress_panel)
        progress_layout.setContentsMargins(0,0,0,0)
        self.operation = text("Ready to prepare.")
        self.completed = text("")
        progress_layout.addWidget(self.operation)
        progress_layout.addWidget(self.progress)
        progress_layout.addWidget(self.completed)
        outer.addWidget(self.progress_panel)
        self.progress_panel.hide()
        footer = QHBoxLayout()
        outer.addLayout(footer)
        self.skip = button(footer,"Close" if studio.isVisible() else "Work offline",self.reject)
        self.skip.setObjectName("ghost")
        self.back = button(footer,"Back",self.previous)
        self.change = button(footer,"Change runner folder",self.browse_folder)
        footer.addStretch()
        self.active = button(footer,"Set active runner",self.accept)
        self.next = button(footer,"Continue",self.advance,True)
        self.finish = button(footer,"Finish",lambda:self.manage("finish"),True)
        for control in self.findChildren(QPushButton):
            control.setAutoDefault(False)
        self.combo.currentIndexChanged.connect(self.render)
        if automatic:
            self.combo.activated.connect(self.use_saved)
        self.layered = None
        self.select(studio.runner_key,prefer=True)
        if self.ready:
            self.goto(READY)
        self.resize(min(584,int(studio.screen().availableGeometry().width()*.92)),400)
        self.fit()

    def fit(self):
        # Size to the current page; keep navigation available on small displays.
        self.layout().activate()
        body = self.scroll.widget()
        width = max(300,self.width()-60)
        height = body.layout().totalHeightForWidth(width)
        if height < 0:
            height = body.sizeHint().height()
        target = height + self.height()-self.scroll.height() + 10
        area = self.screen().availableGeometry()
        self.resize(self.width(),min(max(244,target),int(area.height()*.88)))
        # Qt retains the top edge when the page grows. Keep the footer above
        # the taskbar, respecting the current monitor and the window frame.
        if self.isVisible():
            frame = self.frameGeometry()
            x = max(area.left(), min(frame.left(), area.right()-frame.width()+1))
            y = max(area.top(), min(frame.top(), area.bottom()-frame.height()+1))
            if (x,y) != (frame.left(),frame.top()):
                self.move(x,y)

    @property
    def key(self):
        return self.combo.currentData()

    def toggle(self):
        self.advanced.setVisible(self.advanced.isHidden())
        if self.automatic:
            self.active.setVisible(self.page==SELECT and not self.advanced.isHidden() and bool(self.key))
            self.scan_again.setVisible(not self.advanced.isHidden())
        self.more.setText("▸  Advanced options" if self.advanced.isHidden() else "▾  Advanced options")
        self.fit()
        if not self.advanced.isHidden():
            QTimer.singleShot(0, self.scroll_down)

    def scroll_down(self):
        self.scroll.ensureWidgetVisible(self.more)

    def select(self,key,prefer=False):
        self.rows.clear()
        with QSignalBlocker(self.combo):
            self.combo.clear()
            for k in runners.profiles():
                try:
                    row = self.rows[k] = runners.inspect(k,display=True)
                    version = row["version"] if row["version"] not in row["name"] else ""
                    name = "  ".join(filter(None,(row["name"],version)))
                    if row.get("original_vfs") or row.get("required_layered") is not None:
                        layered = row.get("layered_vfs") if row.get("original_vfs") else row["required_layered"]
                        name += "  ·  VISE 0.9.10 (experimental)" if layered else "  ·  VISE 0.9.7"
                    name += "  ·  "+runners.label(k)
                except ERRORS:
                    if k==runners.REFERENCE:
                        name = "Local library · No runner configured"
                    else:
                        try:
                            name = "Unavailable · "+runners.label(k)
                        except ERRORS:
                            name = "Unavailable · Unreadable profile"
                self.combo.addItem(name,k)
            # Older versions recorded both CPU variants from one LMB folder.
            # Hide only the extra unbound stock entry, retaining its on-disk record.
            standard = {Path(r["original_path"]).parent: k for k, r in self.rows.items()
                        if r.get("original_path") and r["profile_id"] == "lmb-0.8.1"
                        and Path(r["original_path"]).name.lower() == "larp.exe"}
            for k, row in self.rows.items():
                if row.get("stock_target") != "lmb-0.8.1" or not row.get("original_path"):
                    continue
                path = Path(row["original_path"])
                if (path.name.lower() == "larp-znver5.exe" and path.parent in standard
                        and not (runners.directory(k) / "multi-host.json").exists()):
                    self.combo.removeItem(self.combo.findData(k))
                    if key == k:
                        key = standard[path.parent]
            if prefer and key not in self.rows and not self.manual:
                key = preferred(self.rows) or key
            self.combo.setCurrentIndex(self.combo.findData(key))
        self.render()

    def accept_detected(self):
        self.manual = None
        self.render()

    def rescan(self):
        self.select(self.key, prefer=True)

    def browse_folder(self):
        folder=QFileDialog.getExistingDirectory(self,"Select runner folder")
        if not folder:
            return
        self.manual=None
        self.set_busy("Searching the selected folder for compatible runners…")
        self.worker=Work(self,lambda:folder_candidates(folder))
        self.worker.finished.connect(lambda:self.folder_scanned(folder))
        self.worker.start()

    def folder_scanned(self,folder):
        worker,self.worker=self.worker,None
        worker.deleteLater()
        self.set_busy("")
        try:
            if worker.error:
                raise ValueError(worker.error)
            found,hints=worker.result
            if found:
                keys = [runners.add(path) for path in found]
                rows = {key:runners.inspect(key,display=True) for key in keys}
                self.select(preferred_in_folder(rows,self.manual))
                self.begin_setup()
            else:
                self.warning.setText("No compatible runner found. Select the folder containing the existing supported 64-bit runner.")
                self.warning.show()
                self.fit()
        except ERRORS as exc:
            self.warning.setText("Could not check this folder. Choose a different installation.\n"+str(exc))
            self.warning.show()
            self.fit()

    def use_saved(self,*_):
        if self.key in self.rows and not self.worker:
            self.manual=None
            self.render()
            self.begin_setup()

    def open_alternate(self):
        row = self.rows.get(self.key, {})
        if self.worker or not row.get("original_vfs") or row["pairing_status"] != "verified":
            return
        key = self.key
        self.set_busy("Checking the original installation for a separate profile…")
        self.worker = Work(self, lambda: runners.add_alternate(key))
        self.worker.finished.connect(self.alternate_opened)
        self.worker.start()

    def alternate_opened(self):
        worker, self.worker = self.worker, None
        worker.deleteLater()
        self.set_busy("")
        if worker.error:
            self.render()
            self.warning.setText("Could not open a separate profile. " + worker.error.splitlines()[0])
            self.warning.show()
            self.fit()
            return
        self.auto_pending = self.preparation_chain = False
        self.manual = None
        self.goto(SELECT)
        self.select(worker.result)
        if self.key != worker.result or self.key not in self.rows:
            self.unavailable("Separate profile unavailable. Reconnect the original installation and rescan.")
            return
        self.begin_setup()

    def begin_setup(self):
        """Continue only from a deliberate selection, never a speculative rescan."""
        row=self.rows.get(self.key)
        if not row or self.worker is not None:
            return
        if not row.get("profile_id"):
            self.unavailable("Unverified runner version. Choose another installation.")
            return
        if row.get("source_build"):
            self.prepare_source(row)
            return
        if row.get("stock_target") and not row.get("support_available"):
            self.render()
            return
        if row.get("stock_target") or needs_player_setup(row):
            self.prepare_player(row)
            return
        if not runners.supports_startup(row) or row["pairing_status"] != "verified" or row["dependency_status"] in ("missing","unavailable"):
            self.unavailable(setup_blocker(row) + " Offline editing remains available.")
            return
        self.auto_pending=True
        self.requested_folder=""
        self.resource_result=self.resource_notes=""
        self.choosing_resources = False
        self.goto(DATA)
        if self.data_error:
            candidate=game_location(row, self.folder)
            if candidate:
                self.requested_folder=str(candidate)
                from resource_dialog import set_authorization_scope
                if self.layered or set_authorization_scope(self, candidate):
                    self.prepare_original(str(candidate))
                    return
                self.choose_resource_source()
            return
        self.resume_setup()

    def resume_setup(self):
        if self.auto_pending and not self.data_error and not self.environment_error:
            self.goto(PREPARE)
            if self.page==PREPARE:
                self.preparation_chain=True
                self.run_preparation()

    def finish_setup(self):
        if self.auto_pending and self.ready and self.page==READY and self.finish.isEnabled():
            self.auto_pending=False
            self.manage("finish")

    def unavailable(self, message):
        self.goto(SELECT)
        self.warning.setText(message)
        self.warning.show()
        self.browse.show()
        row = self.rows.get(self.key, {})
        self.next.setText("Check again" if row.get("stock_target") or needs_player_setup(row) else "Choose another folder")
        self.next.setEnabled(True)

    def prepare_source(self, row):
        import threading
        from vehicle_runtime import source_player as source
        key = self.key
        target = row["stock_target"]
        sha, stock = row["sha256"], Path(row["path"])
        cached = row.get("source_cached", False)
        if not cached:
            question = QMessageBox(self)
            question.setWindowTitle("Prepare a separate player from source?")
            question.setText("Build " + description(target).partition(" ·")[0] + " on this computer?")
            question.setInformativeText(
                "Your original files stay unchanged. Studio will verify source files, download missing "
                "dependencies and build a separate player. This can take several minutes.\n\n"
                "If needed, setup installs Rust, Microsoft C++ Build Tools and the Windows SDK "
                "(several GiB, administrator permission may be required). Only continue if you accept "
                "these requirements and have permission to use the source. Review the result before enabling VISE.")
            url, original, patched = source.RECIPES[target]
            question.setDetailedText(
                f"Original: {stock}\nSHA-256 {sha}\nRevision {source.RUNNER_PROFILES[target][0]}\n"
                f"{url or source.inputs() / source.source_name(target)}\nInput tree {original}\n"
                f"Adapted tree {patched}\n{source.VISE}\n{source.AGILITY}\n"
                f"Rust {source.RUST} from rust-lang.org, Cargo dependencies from crates.io, "
                "Microsoft Build Tools from visualstudio.microsoft.com. Installed tools remain if cancelled.")
            question.setStandardButtons(QMessageBox.Yes | QMessageBox.Cancel)
            question.setDefaultButton(QMessageBox.Cancel)
            if question.exec() != QMessageBox.Yes:
                return
        self.vise_cancel = threading.Event()
        self.set_busy("Checking the local player…")
        self.skip.setText("Cancel")
        self.skip.setEnabled(True)
        def prepare():
            if cached and not source.pointer(target).is_file():
                raise ValueError("The cached build is no longer available. Select the original folder again.")
            result = source.prepare(stock, sha, consent=True, install=not cached,
                                    progress=self.preparation_progress.emit, cancelled=self.vise_cancel.is_set)
            return key, stock, sha, result
        self.worker = Work(self, prepare)
        self.worker.finished.connect(self.source_finished)
        self.worker.start()

    def source_finished(self):
        worker, self.worker = self.worker, None
        stopped = self.vise_cancel.is_set()
        self.vise_cancel = None
        worker.deleteLater()
        self.skip.setText("Close")
        self.set_busy("")
        self.select(self.key)
        if stopped:
            return
        if worker.error:
            self.unavailable("Preparation stopped. " + worker.error.splitlines()[0])
            self.details.setText(worker.diagnostics)
            return
        key, stock, sha, result = worker.result
        row = self.rows.get(key, {})
        if (self.key != key or row.get("path") != str(stock) or row.get("sha256") != sha
                or row.get("stock_target") != result["target"]):
            self.unavailable("Selection changed. Choose the original folder again.")
            return
        self.prepare_player(row, result)

    def prepare_player(self, row, build=None):
        import threading
        from vehicle_runtime import managed_player, player, player_component
        path, sha = Path(row["path"]), row["sha256"]
        key = self.key
        target = row.get("stock_target")
        self.goto(SELECT)
        direct = bool(row.get("prepare_original"))
        layered = False
        archive = row.get("runner_component")
        pin = player_component.available(target) if archive else None
        if archive and (not pin or pin.archive != archive or build):
            self.unavailable("Player availability changed. Rescan the original folder.")
            return
        if target or not approval(path, sha):
            question = QMessageBox(self)
            if target:
                folder = managed_player.folder_for(key)
                if not build and not row.get("support_available"):
                    self.unavailable(setup_blocker(row))
                    return
                question.setWindowTitle("Prepare a private player?")
                runner_name = description(target).partition(" ·")[0]
                question.setText(f"Set up {runner_name} with original VISE 0.9.7?")
                message = ("Studio uses verified local files in a separate folder. Your original installation "
                           "stays unchanged. No build tools are needed. Allow 100 MiB plus a private copy of "
                           "matching saves. Play through Studio or the prepared profile.")
                if direct:
                    message = ("Studio uses a private copy. The original stays unchanged. "
                               "Allow 500 MiB for the runner, 4.5 GiB on a game drive with hardlinks, "
                               "plus saves and vehicles. Missing Direct3D files need 33.4 MiB from Microsoft.")
                    details = (f"Original: {path}\nSHA-256 {sha}\nPrivate copy: {folder}\n"
                               "The original program stays byte-identical. No compiler is required.\n")
                else:
                    host = pin.host if pin else (build["host"] if build else managed_player.host_hash(target))
                    details = (f"Original: {path}\nSHA-256 {sha}\nPrivate player: {folder}\n"
                               f"SHA-256 {host}\n")
                if pin:
                    message = ("Studio will verify a separate player and set up VISE. Allow 150 MiB "
                               "plus your matching saves. Your original installation stays unchanged.")
                    if pin.url:
                        message += f" Missing player files will be downloaded ({pin.size / 1024**2:.1f} MiB)."
                    from vehicle_runtime.source_player import AGILITY
                    message += " Missing Direct3D files may require a 33.4 MiB download from Microsoft."
                    details += f"Graphics runtime: {AGILITY}\n"
                    details += (f"Player package: {pin.url or player_component.filename(target)}\n"
                                f"SHA-256 {pin.archive}\n")
                    if pin.corresponding_source:
                        details += f"Corresponding source: {pin.corresponding_source}\n"
                if build:
                    message = ("Allow this verified player with the six original VISE files? "
                               "Your original installation stays unchanged.")
                    details += f"Recipe {build['recipe']}\nRuntime inventory {build['manifest']}\n"
            else:
                question.setWindowTitle("Allow VISE for this runner?")
                question.setText("Allow original VISE 0.9.7 for this adapted runner? Use a dedicated folder without other plugins.")
                message = f"{path}\nYour runner stays unchanged. Developer diagnostics stay off."
                details = f"Host SHA-256 {sha}\n"
            # Offer a new pairing only on a fresh, directly supported original.
            # When a private copy has moved, preserve its recorded VISE version.
            choice = None
            if target and direct and not archive and not build:
                try:
                    record = load(runners.directory(key) / "runner.json")
                    if row.get("required_layered") is not None:
                        layered = row["required_layered"]
                    elif "managedSourceSha256" in record:
                        layered = record.get("layeredVfs") is True
                    else:
                        choice = QCheckBox("VISE 0.9.10 (experimental)", question)
                        choice.setObjectName("layeredVfs")
                        choice.setToolTip(LAYERED_NOTICE)
                        question.setCheckBox(choice)
                except ERRORS as exc:
                    self.unavailable("Check the saved runner profile and rescan. " + str(exc))
                    return

            def review(use_layered):
                if use_layered:
                    from vehicle_runtime import stock_player
                    version, url, pin_sha, size = "0.9.10", player.LAYERED_URL, player.LAYERED_PIN, player.LAYERED_SIZE
                    components = stock_player.UPSTREAM_0910
                else:
                    version, url, pin_sha, size = "0.9.7", player.URL, player.PIN, player.SIZE
                    components = player.UPSTREAM_097
                note = ""
                if target and direct:
                    question.setText(f"Allow original VISE {version} for {runner_name}?")
                    if use_layered:
                        note = "Experimental preparation without a META/XML export. " + LAYERED_NOTICE
                    else:
                        note = "VISE 0.9.7 needs a readable startup META/XML file or a verified export."
                        if choice is not None:
                            note += " The experimental option below is for preparation only."
                    if row.get("required_layered") is not None:
                        note += f" This separate profile uses only VISE {version}."
                    note += "\n\n"
                question.setInformativeText(note + message +
                    f"\nMissing VISE files can be downloaded from GitHub ({size / 1024**2:.1f} MiB).")
                question.setDetailedText(details + f"{url}\nZIP SHA-256 {pin_sha}\n" +
                                         "\n".join(f"{k}  {v}" for k,v in components.items()))
            if choice is not None:
                choice.toggled.connect(review)
            review(layered)
            question.setStandardButtons(QMessageBox.Yes | QMessageBox.Cancel)
            question.setDefaultButton(QMessageBox.Cancel)
            if question.exec() != QMessageBox.Yes:
                return
            if choice is not None:
                layered = choice.isChecked()
        self.vise_cancel = threading.Event()
        self.set_busy("Checking VISE 0.9.10…" if layered else "Checking VISE 0.9.7…")
        self.skip.setText("Cancel")
        self.skip.setEnabled(True)
        def install():
            options = dict(consent=True, progress=self.preparation_progress.emit,
                           cancelled=self.vise_cancel.is_set)
            if target:
                if build:
                    options["source_build"] = build["host"]
                if archive:
                    options["component"] = archive
                if direct:
                    options["original_vfs"] = True
                    if layered:
                        options["layered"] = True
                managed_player.prepare(key, path, sha, **options)
            else:
                player.activate(path, sha, **options)
        self.worker = Work(self, install)
        self.worker.finished.connect(self.player_finished)
        self.worker.start()

    def player_finished(self):
        worker, self.worker = self.worker, None
        self.vise_cancel = None
        worker.deleteLater()
        self.skip.setText("Close")
        self.set_busy("")
        self.select(self.key)
        if worker.error:
            row = self.rows.get(self.key, {})
            self.unavailable(setup_blocker(row) if player_runtime_blocked(row) else
                             "Player setup stopped. " + worker.error.splitlines()[0])
            self.details.setText(worker.diagnostics)
        else:
            self.begin_setup()

    def resume_authorized(self, checked):
        if checked and self.requested_folder and not self.worker:
            self.prepare_original(self.requested_folder)
    def select_pair(self):
        # Re-read the destination profile on selection. A copy does not inherit approval.
        self.select(self.pair_key)

    def goto(self, page):
        if page==SELECT:
            self.completed_tasks.clear()
            self.show_operation("Ready to prepare.")
        self.page = page
        if not self.advanced.isHidden():
            self.toggle()
        self.scroll.verticalScrollBar().setValue(0)
        self.render()

    def previous(self):
        self.auto_pending=False
        self.preparation_chain=False
        self.goto(SELECT if self.automatic else self.page-1)

    def summary(self, rows):
        while self.grid.count():
            old = self.grid.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        for index,(caption,value) in enumerate(rows):
            caption_label = text(caption)
            caption_label.setWordWrap(False)
            self.grid.addWidget(caption_label,index,0,Qt.AlignTop)
            if caption=="Executable" and Path(value).is_absolute():
                executable=QLabel(Path(value).name)
                executable.setTextFormat(Qt.PlainText)
                executable.setToolTip(value)
                executable.setTextInteractionFlags(Qt.TextSelectableByMouse)
                self.grid.addWidget(executable,index,1)
                continue
            if caption in ("Location","Original game files","Modded game environment") and Path(value).is_absolute():
                self.grid.addWidget(PathLabel(value),index,1)
                continue
            label = QLabel()
            label.setTextFormat(Qt.PlainText)
            label.setText(str(value))
            label.setWordWrap(True)
            label.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
            label.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.grid.addWidget(label,index,1)
        self.card.setVisible(bool(rows))

    def selected_resources(self):
        return resources(self.home, layered=True) if self.layered else resources(self.home)

    def render(self):
        row = self.rows.get(self.key)
        # Re-evaluate the startup requirements when switching profiles in either direction.
        layered = bool(row and row.get("layered_vfs") is True)
        if self.layered != layered:
            self.layered = layered
            self.folder, self.data_error = self.selected_resources()
            self.requested_folder = self.resource_notes = self.resource_result = ""
            self.choosing_resources = False
            self.permission_controls.setVisible(not layered)
        profile = row["profile_id"] if row else None
        different = bool(row and profile and self.manual and self.manual!=profile)
        conflict = bool(different and runners.supports_startup(row))
        known = runners.supports_startup(row) and row["recognized"]
        binding = ""
        if self.key:
            cfg = runners.directory(self.key)/"multi-host.json"
            if cfg.is_file():
                try:
                    binding = load(cfg)["arguments"][1]
                except ERRORS:
                    binding = "Unreadable binding"
        self.task = task_for(row, binding)
        self.environment_error = deployment_error(self.folder) if not binding and not self.data_error else ""
        target=self.manual or profile
        self.needs_overlay=False
        if (not binding and not self.data_error and self.folder and target in RUNNER_PROFILES
                and target!="larp-city" and not (row and row.get("original_vfs"))):
            try:
                self.needs_overlay=bool(self.environment_error or
                    Path(self.folder).stat().st_dev!=workspace_paths.root(self.home).stat().st_dev)
            except OSError:
                self.needs_overlay=bool(self.environment_error)
            if self.needs_overlay:
                self.environment_error=""
                if not row or not row.get("startup_archive_overlay"):
                    self.task="source"
        self.switch_shared.setVisible(bool(binding and known))
        if binding and known:
            try:
                old=load(cfg)
                self.switch_shared.setEnabled((not old.get("sharedGameSource") or
                    (row.get("startup_archive_overlay") and not old.get("archiveOverlay"))) and not self.data_error and not conflict)
            except ERRORS:
                self.switch_shared.setEnabled(False)
        self.manual_binding.setEnabled(self.task=="bind" and not self.data_error and not conflict)
        self.ready = known and not conflict and not self.data_error and self.task=="ready"
        if conflict or (not row):
            self.page = SELECT
        elif self.page==PREPARE and self.data_error:
            self.page = DATA
        elif self.page==READY and not self.ready:
            self.page = SELECT if conflict or not known else DATA if self.data_error else PREPARE
        self.heading.setText(TITLES[self.page])
        if self.automatic:
            self.skip.setText("Work offline" if self.page==SELECT and not row else "Close")
            self.skip.setVisible(self.page!=READY)
            profiles=self.combo.count()>1 or bool(self.rows.get(runners.REFERENCE,{}).get("abi"))
            self.combo.setVisible(profiles)
            self.picker.layout().itemAtPosition(0,0).widget().setVisible(profiles)
        for i,label in enumerate(self.steps):
            fg,bg = (("#102624","#63dfc7") if i==self.page else
                     ("#8be2ce","#203c39") if i<self.page else ("#9baabb","#222c35"))
            label.setText(f"{i+1}  {('Runner','Game files','Prepare','Ready')[i]}" + ("  ✓" if i<self.page else ""))
            label.setStyleSheet(f"background:{bg};color:{fg};font-weight:600;padding:7px 0;border-radius:5px")
        self.picker.setVisible(self.page==SELECT)

        self.back.setVisible(self.page in (DATA,PREPARE))
        self.change.setVisible(self.page==READY)
        self.active.setEnabled(bool(self.key) and not (conflict and profile))
        self.active.setText("Save for setup only" if row and not known else "Set active runner")
        self.pair_key = None
        if row and self.page==SELECT and (not known or conflict):
            matches = [(r["sha256"] != row["sha256"], bool(r["error"]), k)
                       for k,r in self.rows.items() if k != self.key
                       and runners.supports_startup(r) and r["pairing_status"] == "verified"
                       and (r["profile_id"] == self.manual if self.manual else r["sha256"] == row["sha256"])]
            if matches:
                self.pair_key = min(matches)[2]
        self.use_pair.setVisible(bool(self.pair_key))
        if self.pair_key:
            self.use_pair.setToolTip(self.rows[self.pair_key]["path"])
        self.active.setVisible(self.page==SELECT and (self.key!=self.studio.runner_key or bool(row and self.manual)))
        self.finish.setEnabled(self.ready)
        self.finish.setVisible(self.page==READY)
        self.next.setVisible(self.page!=READY)
        self.next.setEnabled(True)
        self.accept_version.setVisible(different)
        self.more.setVisible(self.page!=DATA)
        if self.page==DATA:
            self.advanced.hide()
        self.more.setText("▸  Advanced options" if self.advanced.isHidden() else "▾  Advanced options")
        for action,control in self.maintenance.items():
            control.setEnabled(action=="folder" or bool(self.key and (
                action in ("open","check") or self.key!=runners.REFERENCE)))
        self.maintenance["remove"].setEnabled(bool(self.key and self.key not in (self.studio.runner_key,runners.REFERENCE)))
        relevant={SELECT:("folder","open","edit","remove","check"),
                  DATA:(),PREPARE:("check","restore"),
                  READY:("open","edit","check","restore")}
        for action,control in self.maintenance.items():
            visible = action in relevant[self.page]
            if action=="restore":
                visible = bool(visible and row and not row.get("player_eligible") and
                               (runners.directory(self.key)/"Backups/latest.json").is_file())
            control.setVisible(visible)
        self.manual_binding.setVisible(self.page==PREPARE and self.task=="bind")
        direct = bool(row and row.get("original_vfs"))
        alternate = direct and not conflict and row["pairing_status"] == "verified"
        caption = ("Separate VISE 0.9.7 profile…" if self.layered else
                   "Separate VISE 0.9.10 profile (experimental)…")
        for control in (self.alternate, self.resource_alternate):
            control.setText(caption)
            control.setToolTip("Open or create the other VISE profile for this installation. "
                               "Your current profile stays unchanged.")
        self.alternate.setVisible(alternate)
        self.resource_alternate.setVisible(bool(alternate and self.data_error))
        self.switch_shared.setVisible(self.page==READY and bool(binding and known) and not direct)
        self.shortcut.setVisible(bool(direct and not self.layered and self.ready and binding and self.page in (SELECT, READY)))
        self.resource_controls.setVisible(self.page==DATA)
        self.details.setVisible(self.automatic)
        self.details.setText(format_status(row)+"\n"+row["limitations"] if row else "No verified installation selected.")
        warning = ""
        title = "Continue"
        values = []
        release = description(profile) if profile else "Version unverified"
        if self.layered:
            release = release.partition(" ·")[0] + " · Original VISE 0.9.10 (experimental, preparation only)"
        elif row and row.get("provider") == "Original VISE 0.9.7":
            release = release.partition(" ·")[0] + " · Original VISE 0.9.7 (no diagnostics)"
        if self.page==SELECT:
            hint = "Select your runner folder, then continue."
            self.browse.setVisible(bool(row))
            self.browse.setText("Change runner folder…")
            if row:
                status = ("Build target mismatch" if conflict and profile else
                          "Check local runner files" if player_runtime_blocked(row) else
                          "Saved player available" if row.get("source_build") and row.get("source_cached") else
                          "Local build available" if row.get("source_build") else
                          "Private player available" if row.get("support_available") else
                          "Offline editing only" if row.get("stock_target") else
                          "Choose an adapted runner" if not known and not needs_player_setup(row) else
                          "Compatible" if self.task in ("ready","bind") else
                          "Preparation needed")
                values = [("Detected runner",description(profile).partition(" ·")[0] if profile else "Version unverified"),("Executable",row["path"]),
                          ("Location",str(Path(row["path"]).parent)),("Architecture",executable_architecture(row["path"]) or "Unverified"),
                          ("Status","Version unverified" if not profile else status)]
                if conflict and profile:
                    warning = runners.target_error(self.manual,row)
                    if self.pair_key:
                        warning += "\nVerified alternative: "+self.rows[self.pair_key]["path"]
                    self.next.setEnabled(False)
                elif row.get("stock_target"):
                    hint = setup_blocker(row)
                    title = "Check and prepare"
                elif not known or player_runtime_blocked(row):
                    warning = ("Original VISE 0.9.7 is required." if needs_player_setup(row)
                               else setup_blocker(row) if profile else "Choose a supported adapted runner.")
                elif self.ready:
                    title = "Continue"
            else:
                hint = "Select the folder containing an existing supported runner."
                title = "Select runner folder…"
        elif self.page==DATA:
            hint = "Select your existing game directory once. Studio copies only the required archive (about 4.5 GiB) into a modded environment and protects the original game files."
            selected=self.requested_folder or self.folder
            values = [("Runner", release), ("Original game files",selected or "No folder selected"),
                      ("Modded game environment",binding or ("Unavailable on this filesystem" if self.environment_error else "Will be prepared automatically"))]
            self.resource_choose.setVisible(bool(selected))
            self.resource_manual.setVisible(not self.layered and bool(selected) and not self.needs_export())
            self.resource_details.setVisible(bool(self.resource_notes))
            if self.choosing_resources:
                hint = "Check the selected game folder and choose how to prepare its resources."
                title = "Use clear files only"
                self.resource_status.setText(
                    "Allow local processing, use clear files only, or select an authorized META/XML file."
                    if self.authorization.isEnabled() else
                    "For protected inputs, select an existing authorized META/XML file.")
            elif self.data_error:
                title = "Select META/XML file…" if self.needs_export() else (
                    "Retry" if self.requested_folder else "Select original game files…")
                self.resource_status.setText(self.resource_result or
                    ("Select the original game directory to prepare its required resources." if not selected
                     else "Check the selected game folder and retry." if self.layered
                     else "Required resources need attention. Retry or select an existing META/XML file."))
                warning = self.data_error.splitlines()[0] if selected or "reconnect" in self.data_error.casefold() else ""
            else:
                self.resource_status.setText(self.resource_result or "Existing resources detected. Resources ready ✓")
                if self.environment_error:
                    hint = "Game resources are verified. You can close setup and compile vehicles locally. Installation requires a compatible modded game environment."
                    warning = self.environment_error
                    self.next.setEnabled(False)
                else:
                    hint = "Game resources are verified. Continue to prepare your runner."
        elif self.page==PREPARE:
            hint = "Only missing components need preparation."
            values = [("Runner",release),("Add-on support","Verified" if known else "Needs preparation"),
                      ("VISE runtime","Verified pair" if row and row["pairing_status"]=="verified" else "Requires attention"),
                      ("Runtime",row["dependency_status"].replace("-"," ").capitalize() if row else "Pending")]
            title = "Continue" if self.task=="ready" else "Prepare" if self.task!="check" else "Check again"
            warning = {"source":"Choose a compatible adapted runner folder.",
                       "repair":"Select a separate folder with a compatible VISE setup.",
                       "runtime":"Your runner is incomplete. Select another installation.",
                       "bind":"Studio will prepare the private game environment.",
                       "check":(row["error"] or row["runtime_recovery"]) if row else ""}.get(self.task,"")
            if self.environment_error:
                warning = self.environment_error
                self.next.setEnabled(False)
        else:
            hint = "This installation is active." if self.key==self.studio.runner_key else "Finish to use this runner in Studio."
            try:
                models = [r["modelId"] for r in library.discover(runners.directory(self.key))]
                count = f"{len(models)} installed" if models else "None installed"
                self.details.setText(self.details.text()+"\nInstalled vehicles · "+", ".join(models))
            except ERRORS as exc:
                count = "Unavailable"
                warning = str(exc)
                self.finish.setEnabled(False)
            values = [("Runner",release),("Executable",row["path"]),("Location",str(Path(row["path"]).parent)),
                      ("Game build",row["game"]),("Integration","Preparation only" if self.layered else "Verified runtime"),
                      ("Vehicles",count)]
        if self.automatic and self.page==SELECT:
            if not row:
                self.heading.setText("Connect your game")
                hint = "Select the folder containing your game runner. Studio checks the version and sets up VISE for compatible runners. You can also edit vehicles offline."
                warning = ""
                if self.key and self.key!=runners.REFERENCE:
                    self.heading.setText("Runner unavailable")
                    hint = "Reconnect the drive and select the runner folder again. If you moved it, choose its new location."
                    warning = "Studio couldn’t verify the saved installation. Your current selection is unchanged."
            else:
                hint = setup_blocker(row) if row.get("stock_target") else "Choose a saved installation or select another folder."
                title = "Use runner" if self.ready else "Check and prepare"
            self.active.hide()
        if self.page == SELECT and row and row.get("required_layered") is not None:
            version = "0.9.10 (experimental)" if row["required_layered"] else "0.9.7"
            hint = f"Separate profile for VISE {version}. Review its pairing before setup."
        if self.page == SELECT and row and (
                (row.get("stock_target") and not (row.get("support_available") or row.get("source_build"))) or
                (not row.get("stock_target") and (player_runtime_blocked(row) or (not known and not needs_player_setup(row))))):
            title = "Choose another folder"
        if self.layered and self.page in (SELECT, READY) and not warning:
            warning = LAYERED_NOTICE
        self.hint.setText(hint)
        self.progress_panel.setVisible(self.page==PREPARE)
        if self.page==PREPARE:
            self.update_progress()
        self.summary(values)
        self.warning.setText(warning)
        self.warning.setVisible(bool(warning))
        self.next.setText(title)
        if self.isVisible():
            QTimer.singleShot(0,self.fit)


    def needs_export(self):
        return bool(not self.layered and self.requested_folder and self.data_error == EXPORT_REQUIRED
                    and not self.choosing_resources)

    def advance(self):
        if self.page==SELECT:
            if self.key not in self.rows:
                self.browse_folder()
                return
            self.browse_folder() if self.next.text()=="Choose another folder" else self.begin_setup()
        elif self.page==DATA:
            if self.needs_export():
                self.choose_manual_xml()
            elif self.choosing_resources or self.data_error:
                if self.requested_folder:
                    self.clear_requested = True
                    self.prepare_original(self.requested_folder)
                else:
                    self.choose_original()
            elif not self.environment_error:
                self.goto(PREPARE)
        elif self.page==PREPARE:
            self.preparation_chain=True
            self.run_preparation()

    def run_preparation(self):
        if self.page!=PREPARE or self.worker is not None or self.environment_error:
            return
        if self.ready:
            self.complete(*PREPARATION_TASKS)
            self.preparation_chain=False
            self.goto(READY)
            self.finish_setup()
            return
        previous=self.task
        if previous!="source":
            self.complete("sources","tools","host")
        if previous in ("runtime","bind"):
            self.complete("components")
        if previous=="bind":
            self.complete("pair")
        if previous in ("source","repair","runtime"):
            self.unavailable("This installation cannot be used. Choose a complete adapted runner folder.")
            return
        elif previous=="bind":
            self.prepare_environment()
        else:
            self.refresh_status()
        if self.worker is None and not (getattr(self,"watch",None) and self.watch.isActive()):
            self.continue_preparation(previous)

    def continue_preparation(self, previous, success=True):
        if success and self.page==READY:
            self.finish_setup()
            return
        if not success or self.task==previous:
            self.preparation_chain=False
            self.show_operation("Preparation paused. Review the message and select Prepare to retry.")
            return
        if self.preparation_chain and self.page==PREPARE:
            QTimer.singleShot(0,self.run_preparation)

    def bind_existing(self):
        if not self.key or self.data_error or self.task!="bind":
            QMessageBox.warning(self,"Game environment","Select a verified runner and prepare the original game files first.")
            return
        path=QFileDialog.getOpenFileName(self,"Select the executable in your existing modded environment","","Windows programs (*.exe)")[0]
        if path:
            try:
                from vehicle_runtime.game_environment import ensure_idle
                ensure_idle(self.key)
                runners.configure(self.key,path)
                self.refresh_status()
            except ERRORS as exc:
                QMessageBox.warning(self,"Cannot use modded game environment",str(exc))

    def prepare_environment(self, *, replace=False):
        from vehicle_runtime import game_environment
        key=self.key
        self.set_busy("Checking the game files and required disk space…")
        self.worker=Work(self,lambda:game_environment.plan(self.home,key,replace=replace))
        self.worker.finished.connect(lambda:self.environment_planned(key,replace))
        self.worker.start()

    def environment_planned(self,key,replace):
        from vehicle_runtime import game_environment
        worker,self.worker=self.worker,None
        worker.deleteLater()
        self.set_busy("")
        try:
            if worker.error:
                raise ValueError(worker.error)
            title,destination,required=worker.result
            import shutil
            available=shutil.disk_usage(next(p for p in (destination,*destination.parents) if p.is_dir())).free
            if required>available:
                raise ValueError(f"Need {required/1024**3:.2f} GiB, only {available/1024**3:.2f} GiB available. Free space at the planned modded environment location or select another workspace.")
            overlay=self.rows[key].get("startup_archive_overlay",False)
            storage_note=("Only the private packs.rpf is copied into the workspace. All other game files are read directly from the original directory." if overlay else
                          "Only packs.rpf is copied. The other files are linked under read protection during play."
                          if self.rows[key].get("original_vfs") else
                          "Only packs.rpf is copied. The existing runner uses shared file references on the game volume.")
            if QMessageBox.question(self,"Prepare modded game environment",
                    f"Use your authorized original game files at {title.parent}?\n"
                    f"Modded game environment: {destination}\n"
                    f"Additional space: {required/1024**3:.2f} GiB. Available: {available/1024**3:.2f} GiB. "
                    +storage_note+" Existing game files and runner caches are retained.",
                    QMessageBox.Yes|QMessageBox.Cancel,QMessageBox.Cancel)!=QMessageBox.Yes:
                self.continue_preparation("bind",False)
                return
            self.set_busy("Preparing modded game environment…")
            self.progress.setToolTip("Copying and verifying the independent private startup archive.")
            self.worker=Work(self,lambda:game_environment.prepare(self.home,key,self.preparation_progress.emit,replace=replace))
            self.worker.finished.connect(self.environment_prepared)
            self.worker.start()
        except ERRORS as exc:
            self.continue_preparation("bind",False)
            QMessageBox.warning(self,"Game environment unavailable",str(exc))

    def environment_prepared(self):
        worker,self.worker=self.worker,None
        worker.deleteLater()
        self.set_busy("")
        if not worker.error:
            self.complete("environment")
        self.refresh_status()
        self.continue_preparation("bind",not worker.error)
        if worker.error:
            QMessageBox.warning(self,"Game environment preparation failed",worker.error+
                                "\nCheck free space, drive access and close running games before retrying.")

    def choose_original(self):
        folder=QFileDialog.getExistingDirectory(self,"Select original game files",self.requested_folder or self.folder)
        if folder:
            self.prepare_original(folder)

    def choose_manual_xml(self):
        folder=self.requested_folder or self.folder
        if not folder:
            self.choose_original()
            return
        path=QFileDialog.getOpenFileName(self,"Select existing startup META/XML",folder,
                                        "Startup resource (*.meta *.xml *.zip);;All files (*)")[0]
        if path:
            self.prepare_original(folder,manual=path)

    def show_resource_diagnostics(self):
        dialog=QMessageBox(self)
        dialog.setWindowTitle("Resource diagnostics")
        dialog.setText(self.resource_status.text())
        dialog.setDetailedText(self.resource_notes or self.data_error)
        export=dialog.addButton("Save local diagnostics…",QMessageBox.ActionRole)
        dialog.addButton(QMessageBox.Close)
        dialog.exec()
        if dialog.clickedButton()==export:
            try:
                default=workspace_paths.root(self.home)/"resource-diagnostics.txt"
                path=QFileDialog.getSaveFileName(self,"Save detailed diagnostics locally",str(default),"Text (*.txt)",
                    options=QFileDialog.Option.DontConfirmOverwrite)[0]
                if path:
                    with Path(path).open("x",encoding="utf-8") as file:
                        file.write(self.resource_notes or self.data_error)
            except ERRORS as exc:
                QMessageBox.warning(self,"Cannot save local diagnostics",str(exc))

    def choose_resource_source(self):
        # The saved workspace status does not describe this newly selected folder.
        self.resource_notes = self.resource_result = ""
        self.choosing_resources = True
        self.render()

    def prepare_original(self,folder,*,manual=None):
        from vehicle_runtime.filesystem import require_build_volume
        self.requested_folder=str(Path(folder).resolve())
        from resource_dialog import set_authorization_scope
        if (not self.layered and not manual and not set_authorization_scope(self, folder)
                and not getattr(self, "clear_requested", False)):
            self.choose_resource_source()
            return
        self.choosing_resources = False
        self.clear_requested = False
        self.resource_notes=""
        self.resource_result=""
        try:
            require_build_volume(workspace_paths.root(self.home))
            existing,error=self.selected_resources()
            if not manual and not error and Path(existing).resolve()==Path(self.requested_folder):
                self.folder,self.data_error=existing,""
                self.resource_result="Existing resources detected. Resources ready ✓"
                self.render()
                self.resume_setup()
                return
            self.resource_manual_path=manual
            self.data_error="Preparing selected game resources."
            self.render()
            self.warning.hide()
            self.resource_status.setText("Detecting game files…")
            self.progress.setRange(0,0)
            self.completed.hide()
            self.set_busy("Detecting game files…")
            folder=self.requested_folder
            self.worker=Work(self,lambda:game_resources.detect_title(folder,require_complete=True))
            self.worker.finished.connect(self.original_detected)
            self.worker.start()
        except ERRORS as exc:
            self.resource_failure(str(exc),str(exc))

    def failure_hint(self):
        return ("Preparation failed. Check the original game folder and retry." if self.layered
                else "Preparation failed — Retry or select an existing file.")

    def resource_failure(self,message,details):
        self.choosing_resources = False
        self.progress.setRange(0,len(PREPARATION_TASKS))
        self.completed.show()
        self.set_busy("")
        self.data_error=message
        self.resource_notes=details
        self.resource_result=self.failure_hint()
        self.render()

    def original_detected(self):
        from resource_dialog import authorize_scan,scan_resources
        worker,self.worker=self.worker,None
        worker.deleteLater()
        if worker.error:
            self.resource_failure(worker.error.splitlines()[0],worker.diagnostics)
            return
        try:
            title=worker.result
            manual=self.resource_manual_path
            data=game_resources.read(self.home)
            name=data["active"] or "Default"
            vise=data["profiles"].get(name,{}).get("vise","")
            if manual or self.layered:
                auth=(None,False,False)
            else:
                from resource_dialog import set_authorization_scope
                set_authorization_scope(self, self.requested_folder)
                auth=authorize_scan(self)
            if auth is None:
                self.resource_failure("Vehicle compiler unavailable. Select Set up vehicle compiler in System and retry.","Tool preparation cancelled.")
                return
            port,authorized,_=auth
            folder=self.requested_folder
            options = {"layered": True} if self.layered else {}
            def prepare():
                return scan_resources(folder,name,vise,authorized_provider_port=port,
                    authorized_protected_read=authorized,manual_changeset=manual,
                    progress=self.preparation_progress.emit,title_hint=title,**options)
            self.resource_status.setText("Reading game resources…")
            self.set_busy("Reading game resources…")
            self.worker=Work(self,prepare)
            self.worker.finished.connect(self.original_prepared)
            self.worker.start()
        except ERRORS as exc:
            self.resource_failure(str(exc),str(exc))

    def original_prepared(self):
        worker,self.worker=self.worker,None
        worker.deleteLater()
        self.progress.setRange(0,len(PREPARATION_TASKS))
        self.completed.show()
        self.set_busy("")
        folder,error=self.selected_resources()
        if worker.error:
            self.resource_notes=worker.diagnostics
            self.data_error=worker.error.splitlines()[0]
        else:
            row,notes=worker.result
            self.resource_notes="\n".join(notes)
            try:
                data=game_resources.read(self.home)
                active=data["profiles"].get(data["active"],{})
                matches=all(active.get(key,"")==row.get(key,"") for key in ("title","catalog","changeset"))
            except ERRORS as exc:
                matches=False
                self.resource_notes+="\n"+str(exc)
            if not matches or "Preparation failed. Profile unchanged." in notes or error or not folder or Path(folder).resolve()!=Path(self.requested_folder):
                if not row.get("title"):
                    self.data_error="No compatible game executable found. Select the folder containing the supported original game files."
                elif not self.layered and not row.get("changeset") and EXPORT_REQUIRED in notes:
                    self.data_error=EXPORT_REQUIRED
                elif not self.layered and not row.get("changeset"):
                    reason=next((n for n in notes if n.startswith("Could not prepare the stock startup META/XML:")),"Startup META/XML could not be verified.")
                    self.data_error=reason.splitlines()[0]+" Retry or select an existing verified file."
                elif not row.get("catalog"):
                    reason=next((n for n in notes if n.startswith("Could not prepare the component catalog:")),"Component catalog could not be prepared.")
                    self.data_error=reason.splitlines()[0]+" Check the original game files and resource diagnostics."
                else:
                    self.data_error=error or "Required resources could not be verified. Check resource diagnostics and retry."
            else:
                self.folder,self.data_error=folder,""
        if self.needs_export():
            self.resource_result="Offline editing remains available."
        else:
            self.resource_result=(self.failure_hint() if self.data_error
                                  else "Resources ready ✓")
        self.select(self.key)
        self.resume_setup()

    def refresh_status(self):
        self.folder, self.data_error = self.selected_resources()
        self.select(self.key)
        if self.ready:
            self.complete(*PREPARATION_TASKS)
            self.goto(READY)

    def update_progress(self):
        count=len(self.completed_tasks)
        self.progress.setValue(count)
        names=[label for key,label in PREPARATION_TASKS.items() if key in self.completed_tasks]
        self.completed.setText(f"{count} of {len(PREPARATION_TASKS)} tasks complete or reused.\n"+(" · ".join(names) if names else "No tasks completed yet."))

    def complete(self, *tasks):
        self.completed_tasks.update(tasks)
        self.update_progress()

    def show_operation(self, message):
        self.operation.setText(message)

    def set_busy(self, message):
        self.progress_panel.setVisible(bool(message) or self.page==PREPARE)
        self.scroll.widget().setEnabled(not message)
        for control in (self.skip,self.next,self.finish,self.back,self.change,self.active,self.shortcut):
            control.setEnabled(not message)
        if message:
            self.show_operation(message)
        elif self.page!=PREPARE:
            self.progress_panel.hide()

    def reject(self):
        if self.vise_cancel is not None:
            self.vise_cancel.set()
        elif self.worker is None:
            super().reject()

    def closeEvent(self, event):
        if self.worker is not None:
            event.ignore()
        else:
            super().closeEvent(event)

    def save_shortcut(self):
        if self.worker:
            return
        from PySide6.QtCore import QStandardPaths
        from vehicle_runtime.launcher_link import save_play_shortcut
        key = self.key
        folder = QFileDialog.getExistingDirectory(self, "Save Play shortcut for this runner",
                    QStandardPaths.writableLocation(QStandardPaths.DesktopLocation))
        if not folder:
            return
        self.set_busy("Checking this installation and creating the Play shortcut…")
        self.worker = Work(self, lambda: save_play_shortcut(key, Path(folder)))
        self.worker.finished.connect(self.shortcut_finished)
        self.worker.start()

    def shortcut_finished(self):
        worker, self.worker = self.worker, None
        worker.deleteLater()
        self.set_busy("")
        if worker.error:
            QMessageBox.warning(self, "Play shortcut", str(worker.error).splitlines()[0])
        else:
            QMessageBox.information(self, "Play shortcut saved",
                f"{worker.result}\n\nDouble-click to play with Studio closed. Keep the extracted folder. "
                "Delete the shortcut to remove it. Your launcher is unchanged.")

    def manage(self, action):
        key=self.key
        try:
            if action=="edit":
                name,ok=QInputDialog.getText(self,"Edit profile","Profile name",text=runners.label(key))
                if ok:
                    runners.rename(key,name)
                    self.select(key)
            elif action=="remove":
                if QMessageBox.question(self,"Remove profile","Hide this profile? Files and packages will be retained. Select its folder again to restore it.")==QMessageBox.Yes:
                    runners.retire(key)
                    self.select(self.studio.runner_key)
            elif action=="open":
                open_path(runners.executable(key).parent)
            elif action=="check":
                self.refresh_status()
                dialog=QMessageBox(self)
                dialog.setWindowTitle("Runner diagnostics")
                dialog.setText("Technical compatibility information for the selected runner.")
                dialog.setDetailedText(runners.diagnostics(key))
                dialog.exec()
            elif action=="finish":
                actual=runners.inspect(key)
                conflict = runners.target_error(self.manual,actual)
                if conflict:
                    raise ValueError(conflict)
                if actual["sha256"] != self.rows[key]["sha256"]:
                    raise ValueError("The executable changed. Rescan and review the new installation.")
                runners.require(key)
                self.done(2)
            elif action=="restore":
                from vehicle_runtime.integration import change
                if QMessageBox.question(self,"Restore backup","Restore the previous approved integration files?",
                                        QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
                    self.set_busy("Restoring the approved backup…")
                    self.worker=Work(self,lambda:change(key,restore=True))
                    self.worker.finished.connect(lambda:self.integration_finished(action))
                    self.worker.start()
        except ERRORS as exc:
            QMessageBox.warning(self,"Runner profiles",str(exc))

    def integration_finished(self,action):
        worker,self.worker=self.worker,None
        worker.deleteLater()
        self.set_busy("")
        if worker.error:
            self.continue_preparation("repair",False)
            QMessageBox.warning(self,"Integration could not finish",worker.error)
            return
        self.refresh_status()
        if action=="prepare" and self.preparation_chain:
            self.continue_preparation("repair")
        else:
            self.show_operation(str(worker.result))
