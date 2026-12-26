"""Routing through the automatic folder picker, including older saved targets."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QComboBox, QDialog
from main import Studio
from vehicle_runtime import runners


@patch("vehicle_runtime.platform_support.IS_WINDOWS", True)
class RunnerPicker(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        for stub in (patch("main.runners.detect"), patch("workspace.HOME",self.root),
                     patch.object(runners,"HOME",self.root)):
            stub.start()
            self.addCleanup(stub.stop)
        self.exe = self.root/"vodka.exe"
        self.exe.write_bytes(b"fixture")
        self.key = runners.add(self.exe)
        runners.save(self.root/"active-runner.json",dict(profile=self.key,target="vodka-0.7.7"))

    def test_browse_conflict_and_accept_without_recursion(self):
        host = Studio()
        self.addCleanup(host.deleteLater)
        inspect = runners.inspect

        def detected(key, **kwargs):
            row = inspect(key, **kwargs)
            return dict(row,profile_id="pascalvodka-0.9.10",version="0.9.10",
                        name="PascalVODKA",recognized=True,abi=1)

        def choose(dialog):
            profiles = dialog.findChild(QComboBox,"runnerProfile")
            self.assertEqual(profiles.currentData(),self.key)
            self.assertEqual(dialog.manual,"vodka-0.7.7")
            self.assertFalse(dialog.accept_version.isHidden())
            self.assertFalse(dialog.finish.isEnabled())
            self.assertFalse(dialog.active.isEnabled())
            self.assertFalse(dialog.next.isEnabled())
            self.assertIn("vodka-0.7.7",dialog.warning.text())
            changes = []
            profiles.currentIndexChanged.connect(changes.append)
            dialog.accept_version.click()
            self.assertTrue(dialog.accept_version.isHidden())
            self.assertIsNone(dialog.manual)
            self.assertEqual(profiles.currentData(),self.key)
            self.assertEqual(changes,[])
            self.assertEqual(runners.saved_target(self.key),"vodka-0.7.7")
            return 1

        with patch.object(runners,"inspect",side_effect=detected),patch.object(QDialog,"exec",choose):
            host.runner_dialog()
        self.assertIsNone(runners.saved_target(host.runner_key))
        self.assertEqual(runners.inspect(host.runner_key)["abi"],0)

    def test_target_is_separate_from_saved_profile(self):
        host = Studio()
        self.addCleanup(host.deleteLater)

        def choose(dialog):
            self.assertEqual(dialog.manual,"vodka-0.7.7")
            self.assertEqual(dialog.key,self.key)
            self.assertFalse(dialog.finish.isEnabled())
            with patch("runner_setup.QFileDialog.getExistingDirectory",return_value=""):
                dialog.browse_folder()
            self.assertEqual(dialog.key,self.key)
            self.assertEqual(dialog.manual,"vodka-0.7.7")
            dialog.begin_setup()
            self.assertIsNone(dialog.worker)
            self.assertFalse(dialog.ready)
            self.assertFalse(dialog.finish.isEnabled())
            self.assertEqual(dialog.next.text(),"Choose another folder")
            return 0

        with patch.object(QDialog,"exec",choose):
            host.runner_dialog()
        reopened = Studio()
        self.addCleanup(reopened.deleteLater)
        self.assertEqual(reopened.runner_key,self.key)
        self.assertEqual(runners.saved_target(self.key),"vodka-0.7.7")
        self.assertTrue(runners.target_conflict(self.key,runners.inspect(self.key)))
        self.assertEqual(runners.inspect(self.key)["abi"],0)
