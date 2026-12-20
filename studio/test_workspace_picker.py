"""Exercise Settings controls with a disposable user profile."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QComboBox, QDialog, QMessageBox, QRadioButton
from main import Studio
import workspace_paths
from vehicle_runtime import library


class WorkspacePicker(unittest.TestCase):
    def test_move_then_reopen_manually_relocated_workspace(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp, patch("main.runners.detect"):
            home = Path(tmp).resolve()/"VehicleForge"
            for name in ("Projects","Builds","Installed"):
                (home/name).mkdir(parents=True)
            host = Studio()
            dest = home.parent/"Ä 車"/"nested"
            moved = home.parent/"moved"
            def visit(path, action):
                def select(dialog):
                    folder = dialog.findChild(QComboBox,"workspaceLocation")
                    folder.setEditText(str(path))
                    options = {name:dialog.findChild(QRadioButton,"workspace_"+name)
                               for name in ("create","move","open")}
                    self.assertEqual(options["open"].isEnabled(),action=="open")
                    self.assertEqual(options["move"].isEnabled(),action=="move")
                    self.assertEqual(options["create"].isEnabled(),action=="move")
                    options[action].click()
                    return QDialog.Accepted
                with patch.object(QDialog,"exec",select):
                    host.settings_dialog()
                self.assertEqual(workspace_paths.root(home),path)
            with patch("workspace.HOME",home), patch.object(library,"HOME",home), \
                    patch.object(QMessageBox,"question",return_value=QMessageBox.Yes), \
                    patch.object(QMessageBox,"warning",side_effect=AssertionError):
                visit(dest,"move")
                dest.rename(moved)
                visit(moved,"open")
                visit(home,"open")
                visit(moved,"open")
            host.deleteLater()
            app.processEvents()
