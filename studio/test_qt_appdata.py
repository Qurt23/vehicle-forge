import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from qt_appdata import configure_identity, migrate_shader_cache


class QtAppDataTests(unittest.TestCase):
    def test_identity_matches_existing_cache_namespace(self):
        with patch("PySide6.QtCore.QCoreApplication.setApplicationName") as name, patch(
                "PySide6.QtGui.QGuiApplication.setApplicationDisplayName") as display:
            configure_identity()
            name.assert_called_once_with("VehicleForge")
            display.assert_called_once_with("Vehicle Forge")

    def test_migration_preserves_existing_and_unrelated_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root/"VehicleForge"
            old = root/"Vehicle Forge"
            source = old/"cache/qtshadercache-fixture"
            target = home/"cache/qtshadercache-fixture"
            source.mkdir(parents=True)
            target.mkdir(parents=True)
            (source/"new").write_bytes(b"shader")
            (source/"same").write_bytes(b"old")
            (target/"same").write_bytes(b"existing")
            (old/"project.vehicle").write_bytes(b"unrelated")
            migrate_shader_cache(home)
            self.assertEqual((target/"new").read_bytes(),b"shader")
            self.assertEqual((target/"same").read_bytes(),b"existing")
            self.assertEqual((source/"same").read_bytes(),b"old")
            self.assertEqual((old/"project.vehicle").read_bytes(),b"unrelated")

    def test_legacy_empty_directory_removed_after_move(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root/"VehicleForge"
            home.mkdir()
            source = root/"Vehicle Forge/cache/qtshadercache-fixture"
            source.mkdir(parents=True)
            (source/"shader").write_bytes(b"cached")
            migrate_shader_cache(home)
            self.assertFalse((root/"Vehicle Forge").exists())
            self.assertEqual((home/"cache/qtshadercache-fixture/shader").read_bytes(),b"cached")
