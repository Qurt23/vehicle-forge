"""Manage local resource profiles without running game executables."""
from functools import partial
from pathlib import Path
from PySide6.QtCore import QThread
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QComboBox, QFormLayout, QLineEdit, QFileDialog, QPlainTextEdit,
    QWidget, QMessageBox, QProgressBar, QInputDialog)
import game_resources as resources
from reference_data import prepare


class Work(QThread):
    def __init__(self, owner, task):
        super().__init__(owner)
        self.task = task
        self.error = None

    def run(self):
        try:
            self.result = self.task()
        except Exception as exc:
            self.error = str(exc) or type(exc).__name__


class Resources(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Game Data & Resources")
        self.resize(800, 570)
        layout = QVBoxLayout(self)
        help_text = QLabel("Choose files you are authorized to use. Discovery stays inside the selected folder. "
                           "The executable identifies the build and its adjacent archives. "
                           "Save activates a profile. Prepare validates and rebuilds its local cache.")
        help_text.setWordWrap(True)
        layout.addWidget(help_text)
        self.controls = QWidget()
        layout.addWidget(self.controls)
        form = QFormLayout(self.controls)
        bar = QHBoxLayout()
        self.names = QComboBox()
        bar.addWidget(self.names, 1)
        def button(row, text, callback):
            b = QPushButton(text)
            b.setAutoDefault(False)
            b.clicked.connect(callback)
            row.addWidget(b)
        button(bar, "New", self.new)
        button(bar, "Remove", self.remove)
        form.addRow("Resource profile", bar)
        self.fields = {}
        for key, label in zip(resources.FIELDS, resources.LABELS):
            row = QHBoxLayout()
            field = self.fields[key] = QLineEdit()
            row.addWidget(field)
            button(row, "Browse…", partial(self.browse, key))
            form.addRow(label, row)
        actions = QHBoxLayout()
        for text, op in (("Discover", "discover"), ("Check files", "check"),
                         ("Save and activate", "save"), ("Prepare / regenerate", "prepare")):
            button(actions, text, partial(self.start, op))
        form.addRow(actions)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.hide()
        layout.addWidget(self.progress)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        layout.addWidget(self.output)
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
        def run():
            if op == "discover":
                if not fields["directory"]:
                    raise ValueError("Select a game data directory first.")
                row, notes = resources.discover(fields["directory"])
                return row, notes + resources.diagnostics(row)
            if op == "check":
                return None, resources.diagnostics(fields)
            if op == "prepare":
                if not all(Path(fields[k]).is_absolute() for k in ("title", "catalog", "changeset")):
                    raise ValueError("Select the title, component catalog and startup XML first.")
                prepare(fields["title"], fields["catalog"], fields["changeset"], profile=fields)
            resources.save(name, fields)
            return None, ["Active profile: " + name,
                          "Three reference tiers regenerated." if op == "prepare" else "Saved. Prepare before native compilation."]
        self.controls.setEnabled(False)
        self.progress.show()
        self.output.setPlainText("Working…")
        self.task = Work(self, run)
        self.task.finished.connect(self.finish_work)
        self.task.start()

    def finish_work(self):
        worker, self.task = self.task, None
        worker.deleteLater()
        self.progress.hide()
        self.controls.setEnabled(True)
        if worker.error:
            self.output.setPlainText(worker.error)
            return
        row, notes = worker.result
        if row is not None:
            for k, field in self.fields.items():
                field.setText(row.get(k, ""))
        else:
            try:
                self.data = resources.read()
            except (OSError, ValueError) as exc:
                notes.append(str(exc))
        self.output.setPlainText("\n".join(notes))

    def reject(self):
        if self.task is None:
            super().reject()

    def closeEvent(self, event):
        if self.task is not None:
            event.ignore()
        else:
            super().closeEvent(event)
