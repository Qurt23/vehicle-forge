"""Two VISE versions sharing one synthetic original, with separate trust decisions."""
import unittest
from unittest.mock import patch

import test_layered_player as fixtures
from vehicle_runtime import managed_player as managed, runners, stock_player as stock
from vehicle_runtime.core import load, save


class AlternateProfile(unittest.TestCase):
    setUp = fixtures.LayeredPlayer.setUp
    original = fixtures.LayeredPlayer.original

    def test_round_trip_and_reactivation_without_changing_primary(self):
        for target in ("vodka-0.9.0", "lmb-0.8.1"):
            for layered in (False, True):
                with self.subTest(target=target, layered=layered):
                    key, exe, sha = self.original(target, str(layered))
                    managed.prepare(key, exe, sha, **self.options, layered=layered)
                    home = runners.directory(key)
                    save(runners.HOME / "active-runner.json", {"profile": key})
                    record = home / "runner.json"
                    first = runners.executable(key)
                    proof = stock.approval_path(first)
                    saved = record.read_bytes(), proof.read_bytes(), first.read_bytes()
                    self.assertIsNone(runners.inspect(key, display=True)["required_layered"])
                    alternate = runners.add_alternate(key)
                    self.assertNotEqual(alternate, key)
                    self.assertEqual(alternate, runners.add_alternate(key))
                    self.assertEqual(runners.add(exe), key)
                    self.assertEqual(runners.active(), key)
                    self.assertEqual(runners.executable(alternate), exe)
                    other = managed.folder_for(alternate) / exe.name
                    other_home = runners.directory(alternate)
                    self.assertFalse(other.exists())
                    self.assertFalse(stock.approval_path(other).exists())
                    self.assertFalse((other_home / "multi-host.json").exists())
                    row = runners.inspect(alternate, display=True)
                    self.assertIs(row["required_layered"], not layered)
                    self.assertTrue(row["prepare_original"])
                    self.assertFalse(runners.supports_startup(row))
                    self.assertEqual(row["pairing_status"], "not-authorized")
                    runners.retire(alternate)
                    self.assertEqual(runners.add_alternate(key), alternate)
                    with self.assertRaises(PermissionError):
                        managed.prepare(alternate, exe, sha, **(self.options | {"consent": False}),
                                        layered=not layered)
                    self.assertFalse(other.exists())
                    managed.prepare(alternate, exe, sha, **self.options, layered=not layered)
                    self.assertEqual(runners.executable(alternate), other)
                    self.assertFalse(first.samefile(other))
                    self.assertTrue(stock.approved(other, target, layered=not layered))
                    self.assertFalse(stock.approved(other, target, layered=layered))
                    row = runners.inspect(alternate, display=True)
                    self.assertIs(row["layered_vfs"], not layered)
                    self.assertIsNone(row["required_layered"])
                    self.assertTrue(row["original_vfs"])
                    self.assertEqual(runners.add_alternate(alternate), key)
                    self.assertEqual(runners.add_alternate(key), alternate)
                    self.assertEqual(runners.add(exe), key)
                    self.assertEqual(runners.add(other), alternate)
                    save(runners.HOME / "active-runner.json", {"profile": alternate})
                    runners.retire(key)
                    self.assertEqual(runners.add_alternate(alternate), key)
                    self.assertEqual(runners.active(), alternate)
                    self.assertEqual(saved, (record.read_bytes(), proof.read_bytes(), first.read_bytes()))
        self.network.assert_not_called()

    def test_wrong_mode_cannot_prepare_or_approve(self):
        key, exe, sha = self.original("vodka-0.9.0", "")
        managed.prepare(key, exe, sha, **self.options)
        alternate = runners.add_alternate(key)
        with self.assertRaises(ValueError):
            managed.prepare(alternate, exe, sha, **self.options)
        player = managed.folder_for(alternate)
        self.assertFalse(player.exists())
        self.assertFalse(stock.approval_path(player / exe.name).exists())

    def test_reject_incomplete_or_changed_original_and_no_approval(self):
        with self.assertRaises(ValueError):
            runners.add_alternate(runners.REFERENCE)
        args = self.original("vodka-0.9.0", "")
        key, exe, _ = args
        with self.assertRaises(ValueError):
            runners.add_alternate(key)
        managed.prepare(*args, **self.options)
        shader = exe.parent / "shader-replace/sample.dxil"
        data = shader.read_bytes()
        shader.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            runners.add_alternate(key)
        shader.write_bytes(data)
        stock.approval_path(runners.executable(key)).unlink()
        with self.assertRaises(ValueError):
            runners.add_alternate(key)
        self.assertEqual(runners.profiles(), [runners.REFERENCE, key])

    def test_invalid_selection_or_existing_folder_never_adopted(self):
        args = self.original("lmb-0.8.1", "")
        key, exe, _ = args
        managed.prepare(*args, **self.options, layered=True)
        with patch.object(runners, "save", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                runners.add_alternate(key)
        alternate = runners.add_alternate(key)
        record = runners.directory(alternate) / "runner.json"
        initial = load(record)
        for override in ({"requiredLayered": 0}, {"requiredLayered": True},
                         {"alternateOf": "0"*24}, {"executable": str(exe.parent / "other.exe")}):
            save(record, initial | override)
            with self.assertRaises(ValueError):
                runners.add_alternate(key)
            with self.assertRaises(ValueError):
                runners.inspect(alternate, display=True)
        record.rename(record.with_name("inactive.json"))
        with self.assertRaises(ValueError):
            runners.add_alternate(key)
        self.assertFalse(record.exists())
        record.with_name("inactive.json").rename(record.with_name("unknown"))
        with self.assertRaises(ValueError):
            runners.add_alternate(key)
        self.assertFalse(record.exists())
