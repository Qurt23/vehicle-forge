"""An inline task strip shared by the library, importer and editor."""
from concurrent.futures import ThreadPoolExecutor, CancelledError
import re
from PySide6.QtCore import QEventLoop, QTimer, Qt
from PySide6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QLabel, QPlainTextEdit,
                               QProgressBar, QPushButton, QSizePolicy, QVBoxLayout, QWidget)


def shareable(details):
    """Hide local paths, command arguments and common secrets in copied logs."""
    details = re.sub(r"(?i)(?:[a-z]:[\\/]|\\\\|/(?:home|users|mnt|media)/)[^\r\n]*",
                     "[local path]", details)
    return re.sub(r"(?im)(token|bearer|password|secret|api[_-]?key|authorization)[\s:=]+.*$",
                  r"\1 [hidden]", details)


class Activity(QWidget):
    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self.details = ""
        self.label = QLabel()
        self.label.setTextFormat(Qt.PlainText)
        self.label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.meter = QProgressBar()
        self.meter.setRange(0, 0)
        self.meter.setFixedSize(96, 4)
        self.meter.setTextVisible(False)
        self.retry = QPushButton()
        self.more = QPushButton("Details")
        self.more.clicked.connect(self.show_details)
        self.dismiss = QPushButton("Dismiss")
        self.dismiss.setObjectName("ghost")
        self.dismiss.clicked.connect(self.hide)
        self.cancel = QPushButton("Cancel")
        self.cancel.clicked.connect(self.stop)
        self.retry.clicked.connect(lambda: self.recovery())
        row = QHBoxLayout(self)
        row.setContentsMargins(16, 4, 16, 4)
        row.addWidget(self.label, 1)
        for widget in (self.meter, self.more, self.retry, self.cancel, self.dismiss):
            row.addWidget(widget)
        self.expiry = QTimer(self)
        self.expiry.setSingleShot(True)
        self.expiry.timeout.connect(self.hide)
        self.hide()

    def stop(self):
        self.cancel.setEnabled(False)
        self.on_cancel()

    def show_details(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Local details")
        dlg.resize(600, 360)
        layout = QVBoxLayout(dlg)
        content = QPlainTextEdit()
        content.setReadOnly(True)
        content.setPlainText(self.details)
        layout.addWidget(content)
        copy = QPushButton("Copy with local paths hidden")
        copy.clicked.connect(lambda: QApplication.clipboard().setText(shareable(self.details)))
        layout.addWidget(copy)
        dlg.exec()

    def report(self, message, *, details="", busy=False, cancel=None, recovery=None,
               action="Retry", error=False):
        self.expiry.stop()
        self.label.setText(message.splitlines()[0])
        self.label.setToolTip(message)
        self.label.setObjectName("error" if error else "brand" if busy else "success")
        self.label.style().polish(self.label)
        self.details = details or message
        self.more.setVisible(bool(details or error))
        self.dismiss.setVisible(not busy)
        self.cancel.setVisible(bool(cancel))
        self.cancel.setEnabled(True)
        self.on_cancel = cancel
        self.retry.setText(action)
        self.recovery = recovery
        self.retry.setVisible(bool(recovery))
        self.meter.setVisible(busy)
        self.show()
        if not busy and not error and not recovery:
            self.expiry.start(7500)

    def failed(self, task, exc, recovery=None, action="Retry"):
        message = str(exc).strip() or type(exc).__name__
        if isinstance(exc, PermissionError):
            hint = "Close locked files or choose a writable workspace."
        elif isinstance(exc, FileNotFoundError):
            hint = "A required file is missing. Reconnect its drive or choose it again."
        else:
            hint = message.splitlines()[0]
        self.owner.say(task+" · "+message, "error")
        self.report(task+" · "+hint, error=True, details=message, recovery=recovery, action=action)


def read_task(ui, label, job):
    """Run parsing off the GUI thread. Cancel discards the result at a safe boundary."""
    if ui.proc or getattr(ui, "reading", False):
        raise ValueError("Wait for the current operation to finish.")
    ui.reading = True
    loop = QEventLoop()
    tick = QTimer()
    cancelled = False

    def stop():
        nonlocal cancelled
        cancelled = True
        ui.activity.report("Cancelling after the current read…", busy=True)

    controls = (ui.stack, ui.tools, ui.menuBar(), ui.statusBar())
    ui.activity.report(label, busy=True, cancel=stop)
    for control in controls:
        control.setEnabled(False)
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(job)
            tick.timeout.connect(lambda: loop.quit() if future.done() else None)
            tick.start(40)
            loop.exec()
            if cancelled:
                raise CancelledError()
            return future.result()
    finally:
        tick.stop()
        for control in controls:
            control.setEnabled(True)
        ui.reading = False
        ui.activity.hide()
