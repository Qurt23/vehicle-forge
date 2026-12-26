"""Manage local resource profiles without running game executables."""
from functools import partial
import os
import traceback
from pathlib import Path
from PySide6.QtCore import QThread
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QComboBox, QFormLayout, QLineEdit, QFileDialog, QPlainTextEdit,
    QWidget, QScrollArea, QMessageBox, QProgressBar, QInputDialog)
import game_resources as resources
from reference_data import prepare


def provider_port():
    port = os.environ.get("VEHICLE_FORGE_STOCK_PORT", "")
    return port if port.isascii() and port.isdecimal() and len(port)<=5 and 1<=int(port)<=65535 else None


EXPORT_REQUIRED = ("The startup file in common.rpf is protected. Select your authorized "
                   "ccs_core_vehicle_nonrpf.meta, equivalent XML or provider ZIP once. "
                   "Studio saves the verified export in this workspace.")


def export_only():
    from tools.setup_sources import image_only
    return not provider_port() and image_only()


def authorization_control(parent, layout):
    from PySide6.QtWidgets import QCheckBox
    box = QCheckBox("Allow local processing of protected game files")
    layout.addWidget(box)
    note = QLabel("Confirm only if you have the necessary rights for the selected folder. "
                  "Leave unchecked to use clear files or an authorized export." +
                  (f" This includes the configured local provider on port {provider_port()}." if provider_port() else ""))
    if export_only():
        box.setEnabled(False)
        box.hide()
        note.setText("This version reads clear game files. Protected startup data requires a separate "
                     "authorized META/XML export.")
    note.setWordWrap(True)
    layout.addWidget(note)
    parent.permission_scope = None
    def remember(checked):
        from PySide6.QtCore import QSettings
        if parent.permission_scope:
            QSettings("Vehicle Forge","Resource permissions").setValue(parent.permission_scope, checked)
    box.toggled.connect(remember)
    return box


def set_authorization_scope(parent, directory):
    import hashlib
    from PySide6.QtCore import QSettings, QSignalBlocker
    if not parent.authorization.isEnabled():
        return False
    key = hashlib.sha256((str(Path(directory).resolve()).casefold()+"|"+str(provider_port())).encode()).hexdigest()
    if parent.permission_scope != key:
        parent.permission_scope = key
        parent.approved_port = provider_port()
        with QSignalBlocker(parent.authorization):
            parent.authorization.setChecked(QSettings("Vehicle Forge","Resource permissions").value(key, False, type=bool))
    return parent.authorization.isChecked()


def authorize_scan(parent, *, require_helper=False):
    from PySide6.QtCore import QSettings
    approved = (parent.authorization.isChecked() and bool(parent.permission_scope)
                and provider_port() == parent.approved_port)
    if parent.permission_scope:
        QSettings("Vehicle Forge","Resource permissions").setValue(parent.permission_scope, approved)
    if approved or require_helper:
        from tools.setup_sources import encoder_ready
        if not encoder_ready():
            from runner_setup import check_build_tools
            if not check_build_tools(parent,encoder_only=True):
                return None
    return parent.approved_port if approved else None, approved, False


def scan_resources(directory,name,vise="",*,authorized_provider_port=None,
                   authorized_protected_read=False,manual_changeset=None,progress=lambda message:None,title_hint=None,layered=False):
    """One preparation path for the wizard and advanced resource editor."""
    manual=None
    if manual_changeset and layered:
        raise ValueError("Select the original VISE 0.9.7 profile to use a startup export.")
    if manual_changeset:
        from provider_inputs import remember_export, selected_export
        manual=str(remember_export(selected_export(manual_changeset)))
    if layered:
        title_hint = title_hint or resources.detect_title(directory, require_complete=True)
    previous=resources.read()
    prior=previous["profiles"].get(name,{})
    if manual and previous["active"]==name and prior.get("changeset")==manual and prior.get("directory") and Path(prior["directory"]).resolve()==Path(directory).resolve():
        from reference_data import environment
        try:
            environment(resources.home())
        except (OSError,ValueError,KeyError):
            pass
        else:
            return dict(prior),["Selected startup META/XML verified. Existing resources reused."]
    progress("Detecting game files…")
    if layered:
        row, notes = resources.layered_inputs(directory, title_hint, progress)
    else:
        row, notes = resources.discover(
            directory, authorized_provider_port=authorized_provider_port,
            authorized_protected_read=authorized_protected_read,progress=progress,title_hint=title_hint)
    if manual:
        row["changeset"]=manual
        notes.append("Selected startup META/XML verified and cached in the workspace.")
    # A previous complete profile for the same title can still serve 0.9.7.
    # No provider, export inbox or stock XML lookup is needed on first use.
    notes.extend(resources.reuse_selected_originals(row, prior))
    # A verified export can satisfy the scan even when the archive itself is protected.
    from local_game_resources import STARTUP_CONSENT_REQUIRED
    protected = f"Could not prepare the stock startup META/XML: {STARTUP_CONSENT_REQUIRED}"
    if protected in notes:
        if row.get("changeset") or layered:
            notes.remove(protected)
        elif export_only():
            notes[notes.index(protected)] = EXPORT_REQUIRED
    notes.extend(resources.diagnostics(row, layered=True) if layered else resources.diagnostics(row))
    if not row.get("title"):
        return row, notes + ["Profile unchanged. Offline editing remains available."]
    if not row.get("vise") and vise:
        row["vise"] = vise
    try:
        progress("Preparing vehicle data…")
        prepare(row["title"], row.get("catalog",""), row.get("changeset",""),
                profile=row, allow_partial=True,reuse=True,progress=progress)
        notes.append("Prepared three reference tiers and the stock identity index.")
        if not row.get("catalog") or (not layered and not row.get("changeset")):
            if (prior.get("catalog") and prior.get("changeset")) or (
                    not previous["active"] and resources.has_index(resources.home())):
                return row, notes + ["Existing profile preserved. Use New to save a partial profile."]
            notes.append("Catalog prepared. Compile packages locally. Installation and startup require the original changeset."
                         if row.get("catalog") else "Partial setup only. Native compilation requires the original component catalog.")
        resources.save(name, row)
    except (OSError, ValueError, KeyError) as exc:
        return row, notes + [str(exc), "Preparation failed. Profile unchanged."]
    return row, notes + ["Active profile: " + name]


class Work(QThread):
    def __init__(self, owner, task):
        super().__init__(owner)
        self.task = task
        self.error = None
        self.failure = None
        self.diagnostics = ""

    def run(self):
        try:
            self.result = self.task()
        except Exception as exc:
            self.error = str(exc) or type(exc).__name__
            self.diagnostics = traceback.format_exc()
            self.failure = exc.with_traceback(None)


class Resources(QDialog):
    def __init__(self, parent, *, close_when_ready=False):
        super().__init__(parent)
        self.close_when_ready=close_when_ready
        self.setWindowTitle("Original game files & resources")
        self.resize(800, 570)
        layout = QVBoxLayout(self)
        help_text = QLabel("Choose your authorized game data folder. Studio detects the build and prepares "
                           "verified resources locally. Processing protected game resources may require authorization. "
                           "You are responsible for ensuring you have the necessary rights. "
                           "Use Advanced for separate resource locations.")
        help_text.setWordWrap(True)
        layout.addWidget(help_text)
        self.controls = QWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.controls)
        layout.addWidget(scroll, 3)
        form = QFormLayout(self.controls)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        bar = QHBoxLayout()
        self.names = QComboBox()
        bar.addWidget(self.names, 1)
        def button(row, text, callback):
            b = QPushButton(text)
            b.setAutoDefault(False)
            if text == "Scan and prepare":
                b.setObjectName("primary")
            b.clicked.connect(callback)
            row.addWidget(b)
        button(bar, "New", self.new)
        button(bar, "Remove", self.remove)
        form.addRow("Resource profile", bar)
        self.fields = {}
        self.advanced = QWidget()
        advanced_form = QFormLayout(self.advanced)
        advanced_form.setContentsMargins(0, 0, 0, 0)
        self.advanced.hide()
        for key, label in zip(resources.FIELDS, resources.LABELS):
            row = QHBoxLayout()
            field = self.fields[key] = QLineEdit()
            row.addWidget(field)
            button(row, "Browse…", partial(self.browse, key))
            if key == "directory":
                form.addRow(label, row)
            else:
                advanced_form.addRow(label, row)
        self.toggle = QPushButton("Advanced · separate files and profiles")
        self.toggle.setCheckable(True)
        self.toggle.setAutoDefault(False)
        self.toggle.toggled.connect(self.advanced.setVisible)
        form.addRow(self.toggle)
        form.addRow(self.advanced)
        actions = QHBoxLayout()
        for text, op in (("Scan and prepare", "discover"), ("Check files", "check"),
                         ("Save and activate", "save")):
            button(actions, text, partial(self.start, op))
        manual = QPushButton("Prepare from selected files")
        manual.setAutoDefault(False)
        manual.clicked.connect(partial(self.start, "prepare"))
        advanced_form.addRow(manual)
        self.authorization = authorization_control(self, layout)
        self.fields["directory"].textChanged.connect(lambda value: set_authorization_scope(self, value))
        set_authorization_scope(self, self.fields["directory"].text())
        form.addRow(actions)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.hide()
        layout.addWidget(self.progress)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        layout.addWidget(self.output, 1)
        self.task = None
        self.names.currentTextChanged.connect(self.load)
        self.reload()

    def reload(self):
        try:
            self.data = resources.read()
        except (ValueError, OSError) as exc:
            self.output.setPlainText(str(exc))
            self.controls.setEnabled(False)
            return
        self.names.blockSignals(True)
        self.names.clear()
        self.names.addItems(sorted(self.data["profiles"]) or ["Default"])
        self.names.setCurrentText(self.data["active"])
        self.names.blockSignals(False)
        self.load(self.names.currentText())

    def load(self, name):
        row = self.data["profiles"].get(name, {})
        for key, field in self.fields.items():
            field.setText(row.get(key, ""))
        self.output.setPlainText("Active profile: " + (self.data["active"] or "none") +
            "\nUse Check files to check this selection. Offline editing does not require game data.")

    def new(self):
        name, ok = QInputDialog.getText(self, "New profile", "Profile name")
        name = name.strip()
        if ok and name:
            if self.names.findText(name) < 0:
                self.names.addItem(name)
            self.names.setCurrentText(name)

    def remove(self):
        name = self.names.currentText()
        if name in self.data["profiles"] and QMessageBox.question(
                self, "Remove profile", "Remove this configuration? Source files and generated caches will remain.") == QMessageBox.Yes:
            try:
                resources.save(name, {}, remove=True)
            except (ValueError, KeyError, OSError) as exc:
                self.output.setPlainText(str(exc))
                return
            self.reload()

    def browse(self, key):
        directory = self.fields["directory"].text()
        if key in ("directory", "vise"):
            value = QFileDialog.getExistingDirectory(self, "Select folder", directory)
        else:
            value = QFileDialog.getOpenFileName(self, "Select original resource", directory)[0]
        if value:
            self.fields[key].setText(value)
            if key == "directory":
                self.start("discover")

    def start(self, op):
        fields = {k: v.text().strip() for k,v in self.fields.items()}
        name = self.names.currentText()
        authorized_provider_port=None
        authorized_protected_read=False
        if op=="discover" and fields["directory"]:
            set_authorization_scope(self,fields["directory"])
            authorization=authorize_scan(self)
            if authorization is None:
                self.output.setPlainText("Resource preparation cancelled. Install the listed tools or select an existing authorized META/XML file.")
                return
            authorized_provider_port,authorized_protected_read,_=authorization
        def run():
            if op == "discover":
                if not fields["directory"]:
                    raise ValueError("Select a game data directory first.")
                return scan_resources(fields["directory"],name,fields.get("vise",""),
                                      authorized_provider_port=authorized_provider_port,
                                      authorized_protected_read=authorized_protected_read)
            if op == "check":
                return None, resources.diagnostics(fields)
            if op == "prepare":
                if not Path(fields["title"]).is_absolute():
                    raise ValueError("Select the matching title executable first.")
                if any(fields[k] and not Path(fields[k]).is_absolute() for k in ("catalog", "changeset")):
                    raise ValueError("Select an absolute path for each original resource you provide.")
                prepare(fields["title"], fields["catalog"], fields["changeset"], profile=fields,
                        allow_partial=True)
                notes = ["Prepared three reference tiers and the stock identity index."]
                notes.extend(resources.diagnostics(fields))
            else:
                notes = ["Saved. Prepare before native compilation."]
            resources.save(name, fields)
            return None, ["Active profile: " + name, *notes]
        self.controls.setEnabled(False)
        self.progress.show()
        self.output.setPlainText("Checking local inputs and preparing references…"
                                 if op in ("discover","prepare") else "Working…")
        self.task = Work(self, run)
        self.task.finished.connect(self.finish_work)
        self.task.start()

    def finish_work(self):
        worker, self.task = self.task, None
        worker.deleteLater()
        self.progress.hide()
        self.controls.setEnabled(True)
        if worker.error:
            self.output.setPlainText("Resource preparation could not finish. Check the selected files and build requirements, then retry.")
            dialog=QMessageBox(self)
            dialog.setIcon(QMessageBox.Warning)
            dialog.setWindowTitle("Resource preparation failed")
            dialog.setText(self.output.toPlainText())
            dialog.setDetailedText(worker.diagnostics)
            dialog.exec()
            return
        row, notes = worker.result
        if row is not None:
            for k, field in self.fields.items():
                field.setText(row.get(k, ""))
        try:
            self.data = resources.read()
        except (OSError, ValueError) as exc:
            notes.append(str(exc))
        self.output.setPlainText("\n".join(notes))
        if self.close_when_ready:
            from runner_setup import resources as ready_resources
            if not ready_resources(resources.home())[1]:
                self.accept()

    def reject(self):
        if self.task is None:
            super().reject()

    def closeEvent(self, event):
        if self.task is not None:
            event.ignore()
        else:
            super().closeEvent(event)
