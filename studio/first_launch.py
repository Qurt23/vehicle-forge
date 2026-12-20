"""Optional local setup for Vehicle Forge."""
from pathlib import Path
import sys
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QWizard, QWizardPage, QVBoxLayout, QLabel,
                               QPushButton, QCheckBox)
from project import HOME, workspace_paths

def setup(window):
    wizard = QWizard(window)
    wizard.setWizardStyle(QWizard.ModernStyle)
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
                 "Open the Kestrel example, import GLB / glTF or convert a GTA V mod with the optional experimental reader. Native builds require authorized local inputs. "
                 "You can return to this assistant from the Vehicle Forge menu.")
    example = QCheckBox("Open Kestrel when finished")
    first.addWidget(example)
    first.addStretch()
    native = page("Game Data & Resources",
                  "Choose one authorized game data folder. Studio looks for a supported title, "
                  "its archives and original provider data. If some inputs are unavailable, "
                  "you can continue offline and finish setup later.")
    status = QLabel()
    status.setWordWrap(True)
    def refresh():
        from game_resources import read, cache_path
        try:
            active = read()["active"]
            import json
            index = cache_path(HOME)
            state = "Offline editing available"
            if index.is_file():
                info = json.loads(index.read_text(encoding="utf8"))
                state = ("Reference cache present" if info.get("startupInputsComplete", True)
                         else "Reference tiers only. Original startup inputs required.")
            status.setText((active or "No named profile") + " · " + state)
        except (ValueError, OSError) as exc:
            status.setText(str(exc))
    def choose():
        window.prepare_references(choose_folder=True)
        refresh()
    button = QPushButton("Choose game data folder…")
    button.clicked.connect(choose)
    native.addWidget(button)
    native.addWidget(status)
    refresh()
    native.addStretch()
    profiles = page("Check the runner and Vise Forge",
                    "Choose VODKA, PascalVODKA or LARP City to check the executable, adapter and plugins. "
                    "Studio can prepare an isolated game environment for a verified runner. Finish returns to Studio.")
    state = QLabel(window.runner_summary())
    state.setTextFormat(Qt.PlainText)
    state.setWordWrap(True)
    def select():
        if window.runner_dialog():
            wizard.accept()
            return
        state.setText(window.runner_summary())
    control = QPushButton("Prepare Game Environment")
    control.clicked.connect(select)
    profiles.addWidget(control)
    from PySide6.QtWidgets import QScrollArea
    details = QScrollArea()
    details.setWidgetResizable(True)
    details.setWidget(state)
    profiles.addWidget(details, 1)

    try:
        location = "Projects, generated packages and build logs are stored under " + str(workspace_paths.root(HOME))
    except (OSError,ValueError,KeyError,TypeError):
        location = "Storage unavailable. Open Settings → Reset Studio Configuration to recover."
    last = page("Local library", location)
    last.addWidget(QLabel("Open Build / Output to inspect validation and compiler diagnostics."))
    last.addStretch()
    result = wizard.exec()
    window.prefs.setValue("setupCompleted", True)
    if result == QWizard.Accepted:
        if example.isChecked():
            root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
            window.open(root/"examples/kestrel/kestrel.vehicle")
