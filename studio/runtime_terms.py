"""One local, per-user agreement for the Microsoft portions of both Windows packages."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QToolButton, QVBoxLayout,
)

from design import S, M, L, XL, disclosure

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
FILE = ROOT / "docs" / "MICROSOFT-RUNTIME.txt"
KEY = "runtimeTerms"
MISSING = "Microsoft runtime terms unavailable. Extract the complete Vehicle Forge ZIP and try again."


def settings():
    # Never inherit acceptance from another application or a machine-wide default.
    prefs = QSettings("VehicleForge", "VehicleForge")
    prefs.setFallbacksEnabled(False)
    return prefs


def document():
    try:
        text = FILE.read_text(encoding="utf-8-sig").strip()
        heading, version, body = text.split("\n", 2)
        if heading != "Microsoft runtime terms" or not version.startswith("Version ") or not body.strip():
            raise ValueError
        number = version.removeprefix("Version ").strip()
        if not number or "Your choice" not in body or "Microsoft references" not in body:
            raise ValueError
        return number, text
    except (OSError, ValueError):
        raise ValueError(MISSING) from None


def identity(terms):
    version, text = terms
    # Checkout line endings and paragraph wrapping are not changes of terms.
    digest = sha256(" ".join(text.split()).encode("utf-8")).hexdigest()
    return {"version": version, "sha256": digest, "accepted": True}


def accepted(prefs, terms):
    try:
        value = json.loads(prefs.value(KEY, ""))
        date = datetime.strptime(value["acceptedAt"], "%Y-%m-%dT%H:%M:%SZ")
        return (prefs.status() == QSettings.NoError and value["accepted"] is True
                and value == dict(identity(terms), acceptedAt=value["acceptedAt"])
                and date.replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc))
    except (TypeError, ValueError, KeyError, RecursionError):
        return False


def start_windows_session():
    # Even verifying the cached encoder launches it for a capabilities query.
    if not allow_start():
        return False
    from tools.bootstrap import prepare_vehicle_compiler
    prepare_vehicle_compiler()
    return True


def require_accepted():
    """Headless Studio workers cannot grant consent or open a second dialog."""
    if sys.platform == "win32" and not accepted(settings(), document()):
        raise ValueError("Open Vehicle Forge Studio first to review the Microsoft runtime terms.")


class TermsDialog(QDialog):
    def __init__(self, terms, parent=None, *, review=False):
        super().__init__(parent)
        self.setWindowIcon(QIcon(str(ROOT / "assets" / "branding" / "app.ico")))
        self.setWindowTitle("Microsoft runtime terms" if review else "Welcome to Vehicle Forge")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(XL, XL, XL, XL)
        layout.setSpacing(M)

        def label(text, style=""):
            item = QLabel(text)
            item.setObjectName(style)
            item.setWordWrap(True)
            layout.addWidget(item)
            return item

        label("MICROSOFT RUNTIME TERMS    ·    " + terms[0], "eyebrow")
        label(self.windowTitle(), "hero")
        if not review:
            label("Vehicle Forge uses Microsoft components to compile textures and run Vise Forge. "
                  "Please review the terms for both packages.")
        label("Vehicle Forge   ·   vehicle-texture-encoder.exe\n"
              "Vise Forge   ·   xinput1_4.dll, vise_core.dll, vise-menu.asi, vise-vfs.asi", "muted")
        details = layout if review else disclosure(layout, "Read the full Microsoft runtime terms")
        reader = QPlainTextEdit()
        reader.setAccessibleName("Full Microsoft runtime terms")
        reader.setReadOnly(True)
        reader.setPlainText(terms[1])
        reader.setTabChangesFocus(True)
        reader.setMinimumHeight(2 * reader.fontMetrics().height() + L)
        details.addWidget(reader)
        if not review:
            label("These terms cover only Microsoft components. Your GPL and MIT rights stay "
                  "unchanged. Studio saves your acceptance on this computer.", "muted")
        self.error = label("", "error")
        self.error.hide()
        actions = QHBoxLayout()
        actions.setSpacing(S)
        actions.addStretch()
        layout.addLayout(actions)
        self.cancel = QPushButton("Close" if review else "Decline and exit")
        self.cancel.setAutoDefault(False)
        self.cancel.clicked.connect(self.reject)
        actions.addWidget(self.cancel)
        if not review:
            self.agree = QPushButton("Accept and continue")
            self.agree.setObjectName("primary")
            self.agree.setAutoDefault(False)
            self.agree.setToolTip("Accept the Microsoft runtime terms for both packages")
            actions.addWidget(self.agree)
        area = self.screen().availableGeometry()
        width = min(592, area.width() - L)
        height = min(550, area.height() - 3 * L)
        if review:
            self.resize(width, height)
        else:
            def fit(expanded):
                # Allow space for wrapped labels at the current display scale.
                layout.activate()
                self.resize(max(width, self.width()), height if expanded else
                            layout.heightForWidth(max(width, self.width())) + M)

            self.findChild(QToolButton, "disclosure").toggled.connect(fit)
            self.resize(width, 1)
            fit(False)

    def save_choice(self, prefs, terms):
        value = dict(identity(terms), acceptedAt=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        prefs.setValue(KEY, json.dumps(value))
        prefs.sync()
        if prefs.status() == QSettings.NoError and accepted(prefs, terms):
            self.accept()
        else:
            self.error.setText("Could not save your choice. Check your Windows settings permissions and retry.")
            self.error.show()


def review_terms(parent):
    try:
        TermsDialog(document(), parent, review=True).exec()
    except ValueError as exc:
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.warning(parent, "Microsoft runtime terms", str(exc))


def allow_start(prefs=None):
    if prefs is None:
        prefs = settings()
    try:
        terms = document()
    except ValueError as exc:
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.warning(None, "Microsoft runtime terms", str(exc))
        return False
    if accepted(prefs, terms):
        return True
    dialog = TermsDialog(terms)
    dialog.agree.clicked.connect(lambda: dialog.save_choice(prefs, terms))
    return dialog.exec() == QDialog.Accepted and accepted(prefs, terms)
