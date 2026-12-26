"""Studio's shared asynchronous build console."""
import codecs
import json
import os
from pathlib import Path
import re
import signal
import subprocess
from vehicle_runtime import platform_support
import sys
import tempfile
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (QApplication, QCheckBox, QFileDialog, QHBoxLayout,
    QLabel, QMessageBox, QProgressBar, QPushButton, QVBoxLayout, QWidget)
from project import workspace_paths, HOME, save, load, package_storage
from activity import shareable
from vehicle_runtime.studio_history import key_for

def start_worker(command, **kwargs):
    # A dedicated POSIX session lets Cancel stop the worker and its encoder together.
    return subprocess.Popen(command, start_new_session=not platform_support.IS_WINDOWS,
                            creationflags=platform_support.no_window_flags(), **kwargs)


TITLES = {"restore":"Install saved vehicle","requirements":"Build readiness", "copy":"Install existing package", "validate":"Validation", "compile":"Compile", "install":"Compile & Install",
          "remove":"Uninstall", "stage":"Startup build", "launch":"Build + launch"}
COLORS = {"info":"#b9ccdf", "success":"#67dba2", "warning":"#ffc66b", "error":"#ff8585"}


class BuildConsole:
    def output_panel(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(5, 3, 5, 3)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.stage_label = QLabel("Ready")
        self.stage_label.setWordWrap(True)
        self.stage_label.setMinimumWidth(94)
        self.elapsed = QLabel("00:00")
        self.overall = QProgressBar()
        self.overall.setFixedWidth(140)
        self.overall.setValue(0)
        self.overall.setFormat("Idle")
        self.pause = QCheckBox("Pause scroll")
        self.pause.toggled.connect(lambda paused: None if paused else self.follow())
        row.addWidget(self.stage_label, 1)
        for widget in (self.overall, self.elapsed, self.pause):
            row.addWidget(widget)
        for title, action in [("Copy", lambda: QApplication.clipboard().setText(shareable(self.log.toPlainText()))),
                              ("Clear", self.log.clear), ("Export", self.export_log),
                              ("Cancel", self.cancel_job)]:
            button = QPushButton(title)
            button.clicked.connect(action)
            row.addWidget(button)
        self.cancel_button = button
        button.setEnabled(False)
        layout.addWidget(self.log)
        return panel

    def export_log(self):
        name = QFileDialog.getSaveFileName(self, "Export build output", str(workspace_paths.location(HOME)/"build.log"),
                                           "Log files (*.log *.txt)")[0]
        if name:
            Path(name).write_text(shareable(self.log.toPlainText()), encoding="utf8")

    def follow(self):
        bar = self.log.verticalScrollBar()
        bar.setValue(bar.maximum())

    def say(self, text, level="info"):
        bar = self.log.verticalScrollBar()
        position = bar.value()
        cursor = QTextCursor(self.log.document())
        cursor.movePosition(QTextCursor.End)
        if not self.log.document().isEmpty():
            cursor.insertBlock()
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(COLORS[level]))
        cursor.insertText(time.strftime("[%H:%M:%S] ") + level.upper() + "  " + str(text), fmt)
        if self.pause.isChecked():
            bar.setValue(position)
        else:
            self.follow()

    def build(self, install):
        self.start_job("install" if install else "compile")

    def validate_async(self):
        self.start_job("validate")

    def start_job(self, action, data=None):
        if action in platform_support.RUNNER_JOBS and not platform_support.IS_WINDOWS:
            QMessageBox.information(self, "Offline mode",
                                    "Runner jobs require Windows. Use Compile to build a package offline.")
            return
        if action in ("install","restore","launch") and not self.proc:
            from vehicle_runtime import runners
            try:
                runners.require(self.runner_key)
                info=runners.inspect(self.runner_key,display=True)
                conflict=runners.target_conflict(self.runner_key,info)
                if conflict:
                    raise ValueError(conflict)
            except (OSError,ValueError,KeyError) as exc:
                self.say(str(exc),"warning")
                if not self.runner_dialog():
                    self.activity.report("Finish runner setup to install vehicles or launch the game.",
                                         details=str(exc), error=True, recovery=self.runner_dialog, action="Runner setup")
                    return
                runners.require(self.runner_key)
                info = runners.inspect(self.runner_key, display=True)
                if runners.target_conflict(self.runner_key, info):
                    return
            if action == "launch" and info.get("layered_vfs") is True:
                from vehicle_runtime.stock_player import LAYERED_NOTICE
                QMessageBox.warning(self, "Launch Game", LAYERED_NOTICE)
                return
        if not self.proc and action in ("compile","install"):
            from system_page import offer_compiler
            if not offer_compiler(self):
                return
        self.console.setCurrentIndex(0)
        if self.proc:
            raise ValueError("A job is already running")
        if action in ("compile", "install", "validate", "requirements"):
            self.sync()
            data = self.p
        self.last_error = ""
        if action=="requirements":
            self.ready_snapshot=None
            self.requirements.setText("Checking project and compiler inputs…")
        self.snapshot = json.dumps(data, sort_keys=True)
        try:
            if action in ("compile","install"):
                root=package_storage.builds(HOME,write=True)
            else:
                root=workspace_paths.root(HOME)/"Jobs"
                root.mkdir(exist_ok=True)
            self.work = Path(tempfile.mkdtemp(dir=root))
            # The GUI outlives a cancelled compiler process on Windows.
            self._scratch = (tempfile.TemporaryDirectory(dir=self.work, prefix="scratch-")
                             if action in ("compile", "install") else None)
        except (OSError,ValueError) as exc:
            self.say(str(exc),"error")
            self.activity.failed("Build folder unavailable",exc,self.settings_dialog,"Settings")
            return
        save(self.work/"job.json", dict(action=action, data=data, runner=self.runner_key,
            scratch=Path(self._scratch.name).name if self._scratch else None,
            owner=key_for(self.path) if action=="install" else None))
        self.output = self.work/"build.log"
        self.action = action
        self.launch_pid = None
        self.started = time.monotonic()
        self.cancelled = False
        self.partial = ""
        self.pending_lines = []
        self.decoder = codecs.getincrementaldecoder("utf8")("replace")
        self.offset = self.steps = 0
        self.total = None  # The compiler can reuse or skip individual stages.
        self.overall.setFormat("")
        self.say(TITLES[action] + " started  /  " + str(self.work))
        args = [] if getattr(sys, "frozen", False) else [str(Path(__file__).with_name("main.py").resolve())]
        if not getattr(sys, "frozen", False):
            from launch_site import child_options
            args.extend(child_options())
            args[:0] = ["-I", "-B", "-u", "-X", "utf8"]
        try:
            with self.output.open("ab", buffering=0) as log:
                self.proc = start_worker([sys.executable, *args, "--worker", str(self.work)],
                    stdin=subprocess.PIPE if action in ("install","copy","restore") else subprocess.DEVNULL,
                    stdout=log, stderr=subprocess.STDOUT,
                    env=dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8"))
        except OSError as exc:
            if self._scratch:
                self._scratch.cleanup()
            self.overall.setValue(0)
            self.say("Worker failed to start: " + str(exc), "error")
            self.stage_label.setText("Start failed")
            self.activity.failed("Worker could not start",exc)
            return
        self.stage_label.setObjectName("")
        self.stage_label.style().polish(self.stage_label)
        self.stage_label.setText("Starting " + TITLES[action])
        self.elapsed.setText("00:00")
        self.cancel_button.setEnabled(action in ("compile","install","validate","requirements"))
        self.activity.report(self.stage_label.text(),busy=True,
                             cancel=self.cancel_job if self.cancel_button.isEnabled() else None)
        self.set_steps(0)
        self.timer.start(60)

    def set_steps(self, done):
        for bar in (self.overall, self.progress):
            bar.setRange(0, self.total or 0)
            bar.setValue(done)
            bar.setFormat("%v / %m stages" if self.total else "")

    def report_build_error(self, issue):
        recovery = self.runner_dialog if self.action=="launch" else None
        label = "Runner setup"
        if issue.startswith("Library saved."):
            recovery, label = lambda:self.start_job("stage"), "Retry startup"
        elif issue.startswith("Native build prerequisites:"):
            issue = "Check your original game files and compiler in System, then retry."
            recovery = self.runner_dialog
            self.ready_snapshot = None
            self.requirements.setText(issue)
        elif self.action == "compile":
            # Never repeat installation, removal or a launch from a generic retry.
            recovery, label = lambda: self.build(False), "Compile again"
        self.activity.report(issue, details=self.log.toPlainText(), error=True,
                             recovery=recovery, action=label)

    def cancel_job(self):
        if not self.proc or self.proc.poll() is not None:
            return
        self.cancel_button.setEnabled(False)
        try:
            (self.work/"commit").touch(exist_ok=False)
        except FileExistsError:
            self.say("Installation is committing. Waiting for completion.", "warning")
            return
        try:
            if platform_support.IS_WINDOWS:
                self.proc.terminate()
            else:
                os.killpg(self.proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            return
        except OSError as exc:
            self.say("Cancellation failed: " + str(exc), "error")
            self.cancel_button.setEnabled(True)
            return
        self.cancelled = True
        self.say("Cancelling build and child processes…", "warning")

    def output_line(self, line):
        pid = re.fullmatch(r"Host PID: ([0-9]{1,10})", line)
        if pid and self.action == "launch":
            self.launch_pid = int(pid[1])
        if line.startswith("Error:"):
            self.last_error = line[6:].strip()
        if line.startswith("@@stage "):
            self.set_steps(self.steps)
            self.steps += 1
            line = line[8:]
            self.stage_label.setText(line)
            self.activity.label.setText(line)
            if line == "Installation":
                self.cancel_button.setEnabled(False)
                self.activity.cancel.hide()
        level = "info"
        if re.search(r"error\b|exception\b|traceback|failed|fatal", line, re.I):
            level = "error"
        elif re.search("warning|unavailable", line, re.I):
            level = "warning"
        self.say(line, level)

    def drain_lines(self):
        # Bound work per UI tick even when a tool writes thousands of lines.
        for line in self.pending_lines[:120]:
            if line:
                self.output_line(line)
        del self.pending_lines[:120]

    def review_install(self, path):
        report = load(path)
        blocked = bool(report["errors"])
        parts = ["Package preflight · "+report["operation"], *report["notes"]]
        for field,title in (("errors","Blocking conflicts"),("warnings","Warnings")):
            if report[field]:
                parts.extend(["",title,*report[field]])
        box = QMessageBox(self)
        box.setWindowTitle("Package preflight")
        box.setTextFormat(Qt.PlainText)
        if len(parts)>14:
            box.setText("\n".join(parts[:12])+"\nSee details for the full report.")
            box.setDetailedText("\n".join(parts))
        else:
            box.setText("\n".join(parts))
        if blocked:
            box.setIcon(QMessageBox.Warning)
            box.setStandardButtons(QMessageBox.Ok)
        else:
            box.setInformativeText("Install this vehicle and prepare game startup?")
            box.setStandardButtons(QMessageBox.Yes | QMessageBox.Cancel)
            box.setDefaultButton(QMessageBox.Cancel)
        link = None
        if not blocked and report.get("launcherLink"):
            link = QCheckBox("Link VODKA Play to this profile (backs up the current runner path)")
            link.setChecked(False)
            box.setCheckBox(link)
            box.setInformativeText("Close the VODKA launcher before installing. Its Play button can use this profile with Studio closed.")
        self.timer.stop()
        try:
            needs_input = bool(link or report["warnings"] or report.get("differentProject"))
            if report.get("differentProject"):
                box.setText("This ID belongs to another or unlinked project. Replace the installed vehicle?\n"+box.text())
            accept = not blocked and (not needs_input or box.exec()==QMessageBox.Yes)
            if not accept and not blocked:
                self.cancelled = True
            command = b"install-link\n" if link and link.isChecked() else b"install\n"
            self.proc.stdin.write(command if accept else b"cancel\n")
            self.proc.stdin.close()
        except (BrokenPipeError,OSError) as exc:
            self.say("Installer stopped: "+str(exc),"error")
        finally:
            self.timer.start(60)

    def poll(self):
        if self.proc.poll() is None and self.proc.stdin and not self.proc.stdin.closed and (self.work/"preflight.json").is_file():
            self.review_install(self.work/"preflight.json")
        seconds = int(time.monotonic() - self.started)
        self.elapsed.setText("%02d:%02d" % divmod(seconds, 60))
        if self.pending_lines:
            self.drain_lines()
            return
        code = self.proc.poll()
        with self.output.open("rb") as stream:
            stream.seek(self.offset)
            chunk = stream.read(32768)
            self.offset = stream.tell()
        end = code is not None and len(chunk) < 32768
        text = self.partial + self.decoder.decode(chunk, final=end)
        lines = re.split(r"\r\n?|\n", text)
        self.partial = lines.pop()
        if end and self.partial:
            lines.append(self.partial)
        self.pending_lines = lines
        self.drain_lines()
        if self.pending_lines or not end:
            return
        self.timer.stop()
        self.progress.hide()
        self.proc = None
        self.cancel_button.setEnabled(False)
        status, level = ("Cancelled", "warning") if self.cancelled else (
            ("Failed (exit %s)" % code, "error") if code else ("Succeeded", "success"))
        if not self.total:
            self.total = 1
        try:
            if self._scratch:
                self._scratch.cleanup()
            if level == "success":
                from build_storage import keep_latest_log
                self.output = keep_latest_log(self.work, self.action)
        except (OSError, ValueError) as exc:
            self.say("Could not finish temporary file cleanup: " + str(exc), "warning")
        self.set_steps(self.total if level == "success" else max(0, self.steps-1))
        summary = TITLES[self.action] + " · " + status
        if self.action == "launch" and level == "success":
            summary = "Runner process started."
            if self.launch_pid:
                self.watch_session(self.launch_pid)
        self.stage_label.setText(summary)
        self.stage_label.setObjectName(level)
        self.stage_label.style().polish(self.stage_label)
        if self.action=="requirements":
            self.requirements.setText("Ready to compile this revision." if level=="success"
                                      else self.last_error or summary)
            if level=="success":
                self.ready_snapshot=self.snapshot
        if level=="error":
            self.report_build_error(self.last_error or "Check the task details and retry.")
        elif level=="warning":
            self.statusBar().showMessage(summary,5000)
            self.activity.hide()
        else:
            self.activity.report(summary, details=self.log.toPlainText())
        if self.stack.currentIndex()==1:
            self.refresh()
        self.say(summary + " in " + self.elapsed.text(), level)
        if self.action in ("validate","compile","install") and self.snapshot == json.dumps(self.p, sort_keys=True):
            self.validation_log.setPlainText(summary + "\n" + str(self.output))
            if level=="success":
                source_only=self.action=="validate"
                self.validation="Source checked" if source_only else "Structure checked"
                if not source_only:
                    self.ready_snapshot = self.snapshot
                    self.requirements.setText("Native inputs checked for this build.")
                self.validation_log.appendPlainText("Source only. Compile to check native resources." if source_only else
                    "Structure checked · Experimental · Driving and gameplay have not been verified by this build.")
            else:
                self.validation=status
            self.clean_state = self.snapshot
            self.update_status()
        if self.action=="requirements" and self.snapshot!=json.dumps(self.p,sort_keys=True):
            self.requirements.setText("Project changed. Check prerequisites again.")
        if self.stack.currentIndex()!=1 and self.action in ("compile", "install", "copy", "restore", "remove", "stage", "launch"):
            self.refresh()

    def watch_session(self, pid):
        """A successful launch job only means that the process was created."""
        from vehicle_runtime import package_status, runners, reference_host, library
        key = self.runner_key
        job = self.work
        try:
            base = runners.directory(key)
            session = load(base/"studio-active.json")
            if session.get("pid") != pid or not session.get("stamp"):
                return
            log = reference_host.session_log_path(base, Path(load(base/"multi-host.json")["root"]))
            binding = base / "runner.json"
            observe = bool(binding.is_file() and load(binding).get("sourceBuild"))
        except (OSError, KeyError, ValueError, TypeError, AttributeError):
            return
        timer = QTimer(self)
        timer.setInterval(2000)
        observed = "pending"
        last_length = 0

        def check():
            nonlocal observed, last_length
            if self.runner_key != key:
                timer.stop()
                timer.deleteLater()
                return
            alive = package_status.process_stamp(pid) == session["stamp"]
            if observe and observed == "pending":
                try:
                    length = min(log.stat().st_size, 1024 * 1024)
                except OSError:
                    length = 0
                if length > last_length or not alive:
                    last_length = length
                    observed = package_status.startup_evidence(log, session)
                    if observed == "observed":
                        self.statusBar().showMessage("Runner selected the private archive and VISE accepted startup.", 9000)
                    elif observed != "pending":
                        self.say("Runner startup check failed · " + observed, "error")
            if alive:
                return
            timer.stop()
            timer.deleteLater()
            self.refresh()
            if self.proc or self.work != job or getattr(self, "reading", False):
                return
            try:
                library.ordinary_path(log)
                with log.open("rb") as stream:
                    stream.seek(max(0, stream.seek(0, 2)-65536))
                    tail = stream.read(65536).lower()
            except (OSError, ValueError):
                tail = b""
            if b"could not initialize direct3d 12" in tail or b"no d3d12 device" in tail:
                issue = "Game closed. Direct3D 12 is unavailable. Use a supported GPU and driver."
            elif b"unhandled exception" in tail or b"panicked at" in tail:
                issue = "The runner stopped unexpectedly. Review the session log before retrying."
            elif observe and observed != "observed":
                issue = ("Game closed without confirming private archive selection and VISE startup. "
                         "Review the session log.")
            else:
                self.statusBar().showMessage("Game session ended.", 5000)
                return
            self.stage_label.setText(issue)
            self.stage_label.setObjectName("error")
            self.stage_label.style().polish(self.stage_label)
            self.say(issue, "error")
            self.activity.report(issue, details=issue+"\nSession log · "+str(log), error=True)

        timer.timeout.connect(check)
        timer.start()
        return timer
