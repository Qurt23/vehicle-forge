"""UI routing, project discovery and small-window regressions with local fixtures."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QLineEdit

import main
from gta5_import import select_vehicle
from import_dialog import auto_import
from studio_library import describe, project_paths


class StudioWorkflows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_import_routes(self):
        ui = Mock()
        with patch("gta5_import.import_vehicle") as gta, patch("import_dialog.open_source") as glb, \
                patch("import_dialog.diagnostics") as review, tempfile.TemporaryDirectory() as folder:
            for path in (Path("a.zip"), Path("a.RAR"), Path("dlc.rpf"), Path(folder)):
                auto_import(ui, path)
                gta.assert_called_with(ui, path)
            glb.assert_not_called()
            for source in ("a.GLB", "a.gltf"):
                auto_import(ui, source)
                glb.assert_called_with(ui, Path(source))
                review.assert_not_called()  # Optional from the Vehicle menu.
            self.assertEqual(gta.call_count, 4)

    def test_filtered_choice_preserves_full_path_and_edition(self):
        choices = [("one/a.yft","Legacy"),("two/a.yft","Enhanced")]
        def select():
            dlg = self.app.activeModalWidget()
            dlg.findChild(QLineEdit).setText("Enhanced")
            dlg.accept()
        QTimer.singleShot(0, select)
        self.assertEqual(select_vehicle(None, choices, {}), choices[1])

    def test_nested_imports_and_identity(self):
        with tempfile.TemporaryDirectory() as temp, patch("studio_library.HOME",Path(temp)):
            path = Path(temp)/"Projects"/"gta5-new"/"import.vehicle"
            path.parent.mkdir(parents=True)
            path.touch()
            self.assertEqual(list(project_paths([])), [path])
            self.assertEqual(list(project_paths([path])), [path])
        data = dict(name="import", model="roadster", source="vehicle.glb", gta5={})
        self.assertEqual(describe(data), ("roadster","GTA V"))
        data["gta5"]["edition"]="Enhanced"
        self.assertEqual(describe(data)[1], "GTA V Enhanced")
        del data["gta5"]
        self.assertEqual(describe(data)[1], "GLB")

    def test_editor_and_library(self):
        with tempfile.TemporaryDirectory() as temp, patch("main._verify_offline", True), \
                patch("workspace.HOME", Path(temp)), patch("studio_library.HOME", Path(temp)):
            ui = main.Studio()
            ui.setAttribute(Qt.WA_DontShowOnScreen)
            try:
                ui.resize(1024, 640)
                self.assertTrue(ui.tools.isHidden())
                source = Path(__file__).resolve().parents[1]/"examples/kiri86/kiri86.vehicle"
                self.assertTrue(ui.open(source))
                self.assertEqual(main.json.dumps(ui.p, sort_keys=True), ui.saved)
                ui.fields["author"].setText("Example")
                ui.home()
                ui.landing.query.setText("kiri_86_low_poly_model")
                self.assertEqual(ui.landing.list.topLevelItemCount(), 1)
                ui.landing.filter.setCurrentIndex(4)
                self.assertFalse(ui.landing.open.isEnabled())
                ui.landing.resume.click()
                self.assertFalse(ui.tools.isHidden())
                self.assertEqual(ui.fields["author"].text(), "Example")
                for index in range(ui.nav.count()):
                    ui.navigate(index)
                    self.assertGreaterEqual(ui.tabs.currentIndex(), 0)
                self.assertLessEqual(ui.minimumSizeHint().width(),1024)
            finally:
                ui.hide()
                ui.deleteLater()
