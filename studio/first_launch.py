"""Optional local setup for Vehicle Forge."""
from pathlib import Path
import sys
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QWizard, QWizardPage, QVBoxLayout, QLabel,
                               QPushButton, QCheckBox)
from project import HOME

def setup(window):
    wizard = QWizard(window)
    wizard.setWindowTitle("Vehicle Forge | Local setup")
    wizard.setMinimumSize(620, 420)
    wizard.setButtonText(QWizard.CancelButton, "Skip setup")

    def page(title, text):
        screen = QWizardPage()
        screen.setTitle(title)
        layout = QVBoxLayout(screen)
        body = QLabel(text)
        body.setWordWrap(True)
        layout.addWidget(body)
        wizard.addPage(screen)
        return layout

    first = page("Import. Build. Drive.",
                 "Explore the editor with the included Kestrel. Native builds require authorized local inputs. "
                 "You can return to this assistant from the Vehicle Forge menu.")
    example = QCheckBox("Open Kestrel when finished")
    first.addWidget(example)
    first.addStretch()
    native = page("Prepare the compiler",
                  "Select an original build 1.0.2.1 title beside levels.rpf and packs.rpf, "
                  "then supply the matching original component catalog and vehicle changeset. "
                  "Reference data stays in your local library.")
    status = QLabel()
    status.setWordWrap(True)
    def refresh():
        try:
            from reference_data import environment, reference
            environment(HOME)
            for suffix in ("", "_hi", "_mid"):
                reference("phoenix"+suffix+".zft")
            status.setText("Three tiers and the encoder are available.")
        except (ValueError, KeyError, OSError) as exc:
            status.setText("Local preparation required." if not (HOME/"reference-v1.json").exists() else str(exc))
    def choose():
        window.prepare_references()
        refresh()
    def scan():
        window.prepare_references(discover=True)
        refresh()
    locate = QPushButton("Find catalog and XML in an authorized loose resource folder")
    locate.clicked.connect(scan)
    native.addWidget(locate)
    button = QPushButton("Select local resources")
    button.clicked.connect(choose)
    native.addWidget(button)
    native.addWidget(status)
    refresh()
    native.addStretch()
    profiles = page("Check the runner and Vise Forge",
                    "Choose a runner to review its adapter and plugin compatibility. "
                    "Launching requires an isolated profile with validated components.")
    state = QLabel(window.runner_summary())
    state.setTextFormat(Qt.PlainText)
    state.setWordWrap(True)
    def select():
        window.runner_dialog()
        state.setText(window.runner_summary())
    control = QPushButton("Runner profiles")
    control.clicked.connect(select)
    profiles.addWidget(control)
    profiles.addWidget(state)
    profiles.addStretch()
    last = page("Local library", "Projects, generated packages and build logs are stored under " + str(HOME))
    last.addWidget(QLabel("Open Build / Output to inspect validation and compiler diagnostics."))
    last.addStretch()
    result = wizard.exec()
    window.prefs.setValue("setupCompleted", True)
    if result == QWizard.Accepted:
        if example.isChecked():
            root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
            window.open(root/"examples/kestrel/kestrel.vehicle")
