"""Export only recognized facts. Free-form log text is never included."""
import json
from pathlib import Path

EVENTS = {
    "project inputs passed": "source validated",
    "unsupported": "unsupported input",
    "missing": "missing prerequisite",
    "invalid": "invalid input",
    "failed": "operation failed",
    "error": "error",
    "warning": "warning",
    "cancel": "cancelled",
}


def summarize(host, lines, issues=()):
    def known(value, choices):
        return next((item for item in choices if item == value), "unknown")

    events = []
    for line in lines:
        for token, label in EVENTS.items():
            if token in line.casefold():
                events.append(label)
                break
    return json.dumps({
        "schema": 1, "editor": "0.1.0-dev.1", "target": "1.0.2.1",
        "runner": known(host.get("name"), ("LARP City", "Vodka 0.7.2 stock", "Vodka 0.8.1 stock", "Vodka 0.7.2 experimental")),
        "version": known(host.get("version"), ("1.2.5 local", "0.7.2")),
        "adapter": known(host.get("abi"), (0, 1)),
        "compatible": bool(host) and host.get("error") == "",
        "issues": [known(i.get("severity"), ("Blocking", "Error", "Warning", "Info")) for i in issues[:100]],
        "recentEvents": events[-30:],
    }, indent=2)


def preview(ui, issues=()):
    from PySide6.QtWidgets import QDialog, QFileDialog, QVBoxLayout, QPlainTextEdit, QPushButton, QMessageBox
    from vehicle_runtime import runners
    try:
        host = runners.inspect(ui.runner_key)
    except (ValueError, KeyError, OSError):
        host = {}
    lines = []
    for log in (ui.log, ui.validation_log):
        lines.extend(log.toPlainText()[-32000:].splitlines())
    text = summarize(host, lines, issues)
    dialog = QDialog(ui)
    dialog.setWindowTitle("Support report preview · local only")
    layout = QVBoxLayout(dialog)
    view = QPlainTextEdit(text)
    view.setReadOnly(True)
    layout.addWidget(view)
    save = QPushButton("Save a new JSON file...")
    layout.addWidget(save)
    dialog.resize(540, 440)

    def write():
        name = QFileDialog.getSaveFileName(dialog, "Save support report", "support.json", "JSON (*.json)")[0]
        if not name:
            return
        try:
            if Path(name).suffix.lower() != ".json":
                raise ValueError("Use a new .json filename")
            with Path(name).open("x", encoding="utf8") as file:
                file.write(text)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(dialog, "Cannot save report", str(exc))
            return
        dialog.accept()

    save.clicked.connect(write)
    dialog.exec()
