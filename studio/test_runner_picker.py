import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QComboBox, QDialog, QPushButton
from main import Studio
from vehicle_runtime import runners


class RunnerPicker(unittest.TestCase):
    def test_target_is_separate_from_saved_profile(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch("main.runners.detect"), \
                patch("workspace.HOME", Path(tmp).resolve()), patch.object(runners, "HOME", Path(tmp).resolve()):
            exe = Path(tmp)/"vodka.exe"
            exe.write_bytes(b"not authorized")
            key = runners.add(exe)
            host = Studio()
            def choose(dialog):
                version = dialog.findChild(QComboBox, "runnerVersion")
                profiles = dialog.findChild(QComboBox, "runnerProfile")
                active = next(b for b in dialog.findChildren(QPushButton) if b.text()=="Set active runner")
                self.assertEqual(version.currentData(), "vodka-0.8.1")
                version.setCurrentIndex(version.findData("pascalvodka-0.9.10"))
                self.assertIsNone(profiles.currentData())
                self.assertFalse(active.isEnabled())
                profiles.setCurrentIndex(profiles.findData(key))
                self.assertTrue(active.isEnabled())
                self.assertEqual(version.currentData(), "vodka-0.8.1")
                return 1
            with patch.object(QDialog, "exec", choose):
                host.runner_dialog()
            self.assertEqual(host.runner_key, key)
            reopened = Studio()
            self.assertEqual(reopened.runner_key, key)
            self.assertEqual(runners.inspect(key)["abi"], 0)
            for window in (host, reopened):
                window.deleteLater()
            app.processEvents()
