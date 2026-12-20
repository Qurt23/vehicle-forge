"""Display the bundled beginner guide without a network connection."""
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QDialog, QVBoxLayout, QTextBrowser, QPushButton


def show(parent):
    guide=Path(__file__).resolve().parents[1]/"docs/QUICK_START.md"
    dialog=QDialog(parent)
    dialog.setWindowTitle("Vehicle Forge Quick Start Guide")
    layout=QVBoxLayout(dialog)
    browser=QTextBrowser()
    browser.setOpenExternalLinks(True)
    browser.document().setBaseUrl(QUrl.fromLocalFile(str(guide.parent)+"/"))
    browser.setMarkdown(guide.read_text(encoding="utf-8"))
    layout.addWidget(browser)
    close=QPushButton("Close")
    close.clicked.connect(dialog.accept)
    layout.addWidget(close)
    dialog.resize(780,600)
    dialog.exec()
