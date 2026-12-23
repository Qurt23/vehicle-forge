"""Display the bundled beginner guide without a network connection."""
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QImageReader, QTextCursor
from PySide6.QtWidgets import QDialog, QVBoxLayout, QTextBrowser, QPushButton


class GuideBrowser(QTextBrowser):
    """Fit the real screenshots into the available viewport without stretching."""
    def __init__(self, path):
        super().__init__()
        self.setOpenExternalLinks(True)
        self.document().setBaseUrl(QUrl.fromLocalFile(str(path.parent)+"/"))
        self.setMarkdown(path.read_text(encoding="utf-8"))
        self.document().setUndoRedoEnabled(False)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        width = max(1, self.viewport().width() - 2*self.document().documentMargin() - 2)
        doc = self.document()
        changes = []
        block = doc.begin()
        while block.isValid():
            it = block.begin()
            while not it.atEnd():
                fragment = it.fragment()
                it += 1
                if not fragment.isValid() or not fragment.charFormat().isImageFormat():
                    continue
                fmt = fragment.charFormat().toImageFormat()
                url = doc.baseUrl().resolved(QUrl(fmt.name()))
                if not url.isLocalFile():
                    continue
                size = QImageReader(url.toLocalFile()).size()
                if not size.isValid() or size.isEmpty():
                    continue
                target = min(size.width(), width)
                if fmt.width() != target:
                    fmt.setWidth(target)
                    fmt.setHeight(target * size.height() / size.width())
                    changes.append((fragment.position(), fmt))
            block = block.next()
        for position, fmt in changes:
            cursor = QTextCursor(doc)
            cursor.setPosition(position)
            cursor.setPosition(position + 1, QTextCursor.KeepAnchor)
            cursor.setCharFormat(fmt)


def show(parent):
    guide=Path(__file__).resolve().parents[1]/"docs/QUICK_START.md"
    dialog=QDialog(parent)
    dialog.setWindowTitle("Vehicle Forge Quick Start Guide")
    layout=QVBoxLayout(dialog)
    browser=GuideBrowser(guide)
    layout.addWidget(browser)
    close=QPushButton("Close")
    close.clicked.connect(dialog.accept)
    layout.addWidget(close)
    dialog.resize(780,600)
    dialog.exec()
