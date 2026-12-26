"""Consent, selection and game-data gates for the two original-runner modes."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

import main  # Configure the same imports as Studio.
import runner_setup as setup
from project import load, save
from vehicle_runtime import managed_player, player, runners, stock_player


class LayeredSetupTests(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.host = QWidget()
        self.host.runner_key = runners.REFERENCE
        self.addCleanup(self.host.deleteLater)
        self.rows = {}
        self.inspect = runners.inspect
        for context in (
            patch("vehicle_runtime.platform_support.IS_WINDOWS", True),
            patch.object(runners, "HOME", self.root),
            patch.object(runners, "inspect", side_effect=lambda key, **kw: self.rows[key]),
            patch.object(setup.Work, "start"),
        ):
            context.start()
            self.addCleanup(context.stop)

    def install(self, target, *, private=False, layered=False):
        family, version = target.split("-")
        exe = self.root / target / ("larp.exe" if family == "lmb" else "vodka.exe")
        exe.parent.mkdir()
        exe.write_bytes(b"fixture")
        key = runners.add(exe)
        self.rows[key] = dict(self.inspect(key, display=True),
            name=family, version=version, profile_id=target, sha256=stock_player.PINS[target][0],
            stock_target=None if private else target, abi=0, game="1.0.2.1",
            support_available=True, prepare_original=not private, recognized=private,
            original_vfs=private, layered_vfs=layered, error="",
            provider=stock_player.FORGE_NAME if layered else "Original VISE 0.9.7",
            pairing_status="verified" if private else "not-authorized", dependency_status="available")
        return key

    def dialog(self, key):
        self.host.runner_key = key
        dialog = setup.RunnerSetup(self.host, self.root, automatic=True)
        self.addCleanup(dialog.deleteLater)
        return dialog

    def test_new_original_defaults_to_forge_and_review_follows_selection(self):
        for target, opt_in in (("vodka-0.9.0", True), ("lmb-0.8.1", False)):
            with self.subTest(target=target), patch.object(setup, "resources", return_value=("GameData", "")):
                key = self.install(target)
                dialog = self.dialog(key)
                def review(box):
                    choice = box.checkBox()
                    self.assertTrue(choice.isChecked())
                    self.assertIn("recommended", choice.text())
                    self.assertEqual(box.defaultButton(), box.button(QMessageBox.Cancel))
                    for enabled in (False, True, opt_in):
                        choice.setChecked(enabled)
                        self.assertIn("0.9.10" if enabled else "0.9.7", box.text())
                        self.assertIn("No separate META/XML" if enabled else "readable startup",
                                      box.informativeText())
                        self.assertIn(player.LAYERED_URL if enabled else player.URL, box.detailedText())
                        self.assertIn(player.LAYERED_PIN if enabled else player.PIN, box.detailedText())
                        self.assertNotIn(player.PIN if enabled else player.LAYERED_PIN, box.detailedText())
                        components = stock_player.FORGE_0910 if enabled else player.UPSTREAM_097
                        self.assertEqual(len(components), 6)
                        for name, digest in components.items():
                            self.assertIn(f"{name}  {digest}", box.detailedText())
                    return QMessageBox.Yes
                with (patch.object(QMessageBox, "exec", review),
                      patch.object(managed_player, "prepare") as prepare):
                    dialog.begin_setup()
                    dialog.worker.task()
                    prepare.assert_called_once()
                    options = prepare.call_args.kwargs
                    self.assertIs(options["consent"], True)
                    self.assertIs(options["original_vfs"], True)
                    if opt_in:
                        self.assertIs(options["layered"], True)
                    else:
                        self.assertNotIn("layered", options)

    def test_cancellation_and_recovery_do_not_change_pairing(self):
        key = self.install("vodka-0.9.0")
        with patch.object(setup, "resources", return_value=("", "Select files")):
            dialog = self.dialog(key)
            def cancel(box):
                box.checkBox().setChecked(True)
                return QMessageBox.Cancel
            with patch.object(QMessageBox, "exec", cancel), patch.object(setup, "Work") as work:
                dialog.begin_setup()
                work.assert_not_called()
            # A missing private copy can leave the original executable selected.
            record = runners.directory(key) / "runner.json"
            for layered in (True, False):
                data = load(record)
                data.update(managedSourceSha256=self.rows[key]["sha256"], originalVfs=True, layeredVfs=layered)
                save(record, data)
                def check_repair(box):
                    self.assertIsNone(box.checkBox())
                    self.assertIn(player.LAYERED_PIN if layered else player.PIN, box.detailedText())
                    return QMessageBox.Cancel
                with patch.object(QMessageBox, "exec", check_repair):
                    dialog.begin_setup()
                    self.assertIsNone(dialog.worker)

    def test_switch_restores_xml_gate_and_keeps_all_stock_checks(self):
        light = self.install("vodka-0.9.0", private=True, layered=True)
        regular = self.install("lmb-0.8.1", private=True)
        archive = self.root / "packs.rpf"
        archive.touch()
        resource = {"profiles": {"Game": {"directory": str(self.root)}}, "active": "Game"}
        with (patch.object(setup.game_resources, "read", return_value=resource),
              patch.object(setup.game_resources, "cache_path", return_value=archive),
              patch.object(setup.reference_data, "environment",
                           side_effect=[{"archive": archive}, ValueError("Missing XML"), {"archive": archive}]) as check,
              patch.object(setup.reference_data, "handling_ready") as handling,
              patch.object(setup.reference_data, "stock_ids", side_effect=[range(327), range(326)]),
              patch.object(setup, "deployment_error", return_value="")):
            dialog = self.dialog(light)
            self.assertEqual(dialog.data_error, "")
            dialog.select(regular)
            self.assertEqual(dialog.data_error, "Missing XML")
            dialog.select(light)
            self.assertIn("stock index", dialog.data_error)
            self.assertEqual(check.call_args_list, [call(self.root, layered=True), call(self.root),
                                                    call(self.root, layered=True)])
            self.assertEqual(handling.call_count, 2)

    def test_layered_scan_keeps_protected_processing_and_manual_export_off(self):
        key = self.install("lmb-0.8.1", private=True, layered=True)
        row = dict(title="game.exe", catalog="catalog", directory=str(self.root))
        resource = {"profiles": {"Game": row}, "active": "Game"}
        with (patch.object(setup, "resources", return_value=("", "Select game files")) as state,
              patch.object(setup.game_resources, "read", return_value=resource),
              patch.object(setup, "deployment_error", return_value=""),
              patch("resource_dialog.authorize_scan") as authorize,
              patch("resource_dialog.scan_resources", return_value=(row, [])) as scan):
            dialog = self.dialog(key)
            dialog.goto(setup.DATA)
            dialog.requested_folder = str(self.root)
            dialog.resource_manual_path = None
            dialog.worker = Mock(error=None, result=row["title"])
            dialog.original_detected()
            dialog.worker.run()
            authorize.assert_not_called()
            scan.assert_called_once()
            args = scan.call_args.kwargs
            self.assertIs(args["layered"], True)
            self.assertFalse(args["authorized_protected_read"])
            self.assertIsNone(args["authorized_provider_port"])
            state.return_value = (str(self.root), "")
            dialog.original_prepared()
            self.assertEqual(dialog.data_error, "")
            self.assertTrue(dialog.permission_controls.isHidden())
            self.assertTrue(dialog.resource_manual.isHidden())
            self.assertFalse(dialog.needs_export())
            state.assert_called_with(self.root, layered=True)

    def test_separate_profiles_keep_fixed_pairings_and_offer_escape_from_missing_xml(self):
        for target, required in (("vodka-0.9.0", True), ("lmb-0.8.1", False)):
            with self.subTest(target=target), patch.object(setup, "resources", return_value=("", setup.EXPORT_REQUIRED)):
                key = self.install(target, private=True, layered=not required)
                dialog = self.dialog(key)
                current = runners.directory(key) / "runner.json"
                before = current.read_bytes()
                other = key[1:] + key[0]
                pending = dict(self.rows[key], original_vfs=False, layered_vfs=False,
                               required_layered=required, stock_target=target, prepare_original=True,
                               pairing_status="not-authorized")
                def open_profile(original):
                    self.assertEqual(original, key)
                    self.rows[other] = pending
                    runners.directory(other).mkdir(parents=True)
                    save(runners.directory(other) / "runner.json", load(current))
                    return other

                if required:
                    dialog.requested_folder = str(self.root)
                    dialog.goto(setup.DATA)
                    self.assertTrue(dialog.needs_export())
                    control = dialog.resource_alternate
                else:
                    dialog.toggle()
                    control = dialog.alternate
                self.assertFalse(control.isHidden())
                expected = stock_player.FORGE_NAME if required else "VISE 0.9.7"
                self.assertIn(expected, control.text())
                with patch.object(runners, "add_alternate", side_effect=open_profile):
                    control.click()
                    dialog.worker.run()
                def review(box):
                    self.assertIsNone(box.checkBox())
                    self.assertIn(expected, box.text())
                    self.assertIn("separate profile", box.informativeText())
                    self.assertIn(player.LAYERED_PIN if required else player.PIN, box.detailedText())
                    return QMessageBox.Cancel
                with patch.object(QMessageBox, "exec", review):
                    dialog.alternate_opened()
                self.assertEqual(dialog.key, other)
                self.assertIn(expected, dialog.combo.currentText())
                self.assertEqual(dialog.page, setup.SELECT)
                self.assertIn(expected, dialog.hint.text())
                self.assertTrue(dialog.alternate.isHidden())
                self.assertIsNone(dialog.worker)
                self.assertEqual(self.host.runner_key, key)
                self.assertEqual(current.read_bytes(), before)

    def test_verified_forge_launch_reaches_the_job_queue(self):
        from build_console import BuildConsole
        for target in ("vodka-0.9.0", "lmb-0.8.1"):
            key = self.install(target, private=True, layered=True)
            window = Mock(proc=None, runner_key=key)
            with (patch.object(runners, "require"), patch.object(runners, "target_conflict", return_value=None),
                  patch.object(QMessageBox, "warning") as warn):
                # Stop at the first job dispatch step without creating a real process.
                window.console.setCurrentIndex.side_effect = StopIteration
                with self.assertRaises(StopIteration):
                    BuildConsole.start_job(window, "launch")
                warn.assert_not_called()
                window.console.setCurrentIndex.assert_called_once_with(0)
                window.runner_dialog.assert_not_called()

    def test_reuse_verified_alternate_does_not_repeat_pairing(self):
        key = self.install("vodka-0.9.0", private=True)
        other = key[1:] + key[0]
        runners.directory(other).mkdir(parents=True)
        save(runners.directory(other) / "runner.json", load(runners.directory(key) / "runner.json"))
        self.rows[other] = dict(self.rows[key], layered_vfs=True, provider=stock_player.FORGE_NAME)
        save(runners.directory(other) / "multi-host.json", dict(arguments=["run", "game.exe"]))
        with (patch.object(setup, "resources", return_value=("GameData", "")),
              patch.object(setup, "deployment_error", return_value=""),
              patch.object(runners, "require") as require,
              patch.object(runners, "add_alternate", return_value=other),
              patch.object(QMessageBox, "exec") as approve):
            dialog = self.dialog(key)
            dialog.open_alternate()
            dialog.worker.run()
            dialog.alternate_opened()
            self.assertEqual(dialog.key, other)
            self.assertTrue(dialog.layered)
            approve.assert_not_called()
            require.assert_called_once_with(other)
            self.assertEqual(dialog.result(), 2)
