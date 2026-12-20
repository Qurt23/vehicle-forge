import json
import unittest
from pathlib import Path
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from main import Studio
from light_assignments import resolve


class LightingPanelTests(unittest.TestCase):
    def test_edit_restore_and_reopen(self):
        app=QApplication.instance() or QApplication([])
        with patch("main.runners.detect"):
            host=Studio()
        host.setAttribute(Qt.WA_DontShowOnScreen)
        host.open(Path(__file__).resolve().parents[1]/"tests/fixtures/panel_vehicle/panel_vehicle.vehicle")
        host.navigate(11)
        panel=host.lighting
        self.assertIs(host.view.lighting,panel)
        self.assertTrue(panel.auto)
        panel.tree_items["8:0"].setSelected(True)
        self.assertTrue(panel.overlay)
        panel.tree.clearSelection()
        self.assertFalse(panel.overlay)
        for key in ("8:0","17:0"):panel.tree_items[key].setSelected(True)
        panel.role.setCurrentIndex(0)
        panel.strength.setValue(6)
        panel.apply()
        self.assertEqual(len(panel.changes),2)
        panel.refresh(True)
        cfg=json.loads(json.dumps(host.p["config"]))
        self.assertTrue(resolve(host.doc,host.data,cfg))
        self.assertEqual(cfg["lighting"]["changes"]["8:0"]["strength"],6)
        panel.change({"role":"ignore"})
        self.assertEqual(panel.state("8:0")[0],"ignore")
        panel.history(False)
        self.assertEqual(panel.state("8:0")[0],"daytime")
        panel.history(True)
        self.assertEqual(panel.state("8:0")[0],"ignore")
        panel.change(None)
        self.assertFalse(panel.changes)
        host.hide()
        app.processEvents()
