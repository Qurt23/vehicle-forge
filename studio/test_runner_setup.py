import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QWidget, QMessageBox
from PySide6.QtTest import QTest
import main
import runner_setup as setup
from project import save
from vehicle_runtime import runners


class RunnerSetupTests(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.host = QWidget()
        self.host.runner_key = runners.REFERENCE
        self.addCleanup(self.host.deleteLater)
        self.rows = {}
        self.inspect = runners.inspect
        for p in (patch("vehicle_runtime.platform_support.IS_WINDOWS", True),
                  patch.object(runners, "HOME", self.root),
                  patch.object(runners, "inspect", side_effect=lambda key, **kw: self.rows[key]),
                  patch.object(setup, "resources", return_value=("GameData", ""))):
            p.start()
            self.addCleanup(p.stop)

    def install(self, version="0.8.1", **changes):
        exe = self.root/version/"evaluation-pair"/"vodka.exe"
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b"fixture")
        key = runners.add(exe)
        row = dict(self.inspect(key, display=True), name="VODKA", version=version,
                   profile_id="vodka-"+version, abi=1, recognized=True, game="1.0.2.1",
                   error="", pairing_status="verified", dependency_status="available", missing=[])
        row.update(changes)
        self.rows[key] = row
        save(runners.directory(key)/"multi-host.json", dict(arguments=["run", "game.exe"]))
        return key

    def dialog(self):
        d = setup.RunnerSetup(self.host, self.root)
        self.addCleanup(d.deleteLater)
        return d

    def test_offline_resources_do_not_need_runner_setup(self):
        with patch("vehicle_runtime.platform_support.IS_WINDOWS", False), \
                patch("tools.setup_sources.encoder_ready", return_value=True), \
                patch("runner_setup.RunnerSetup") as dialog:
            self.assertTrue(setup.check_build_tools(self.host, encoder_only=True))
            dialog.assert_not_called()

    def test_known_stock_selection_offers_private_setup_without_marking_it_ready(self):
        key = self.install("0.9.0", stock_target="vodka-0.9.0", support_available=True, abi=0,
                           pairing_status="not-authorized", dependency_status="missing",
                           error="No startup adapter", game="unconfigured")
        dialog = self.dialog()
        dialog.select(key)
        self.assertEqual(dialog.next.text(), "Check and prepare")
        self.assertTrue(dialog.next.isEnabled())
        self.assertFalse(dialog.ready)
        self.assertIn("private player", dialog.hint.text())
        with patch.object(dialog, "prepare_player") as prepare:
            dialog.advance()
            prepare.assert_called_once_with(self.rows[key])

    def test_precompiled_choice_uses_one_pairing_prompt_and_no_build(self):
        from vehicle_runtime import player_component
        target = "vodka-0.9.0"
        pin = player_component.review(target)
        key = self.install("0.9.0", stock_target=target, support_available=True,
                           runner_component=pin.archive, abi=0, pairing_status="not-authorized",
                           dependency_status="missing", game="unconfigured")
        dialog = self.dialog()
        dialog.select(key)
        self.assertIn("verify", dialog.hint.text())
        with (patch.object(player_component, "available", return_value=pin),
              patch.object(dialog, "prepare_source") as build,
              patch.object(QMessageBox, "exec", return_value=QMessageBox.Cancel) as ask):
            dialog.advance()
            ask.assert_called_once()
            build.assert_not_called()
            self.assertIsNone(dialog.worker)
            self.assertFalse(dialog.ready)

    def test_developer_build_offers_preparation_but_keeps_abi_zero(self):
        key = self.install("0.8.1", profile_id="lmb-0.8.1", stock_target="lmb-0.8.1",
                           support_available=False, source_build=True, source_cached=False, abi=0,
                           pairing_status="not-authorized", dependency_status="missing", game="unconfigured")
        dialog = self.dialog()
        dialog.select(key)
        self.assertIn("verified source", dialog.hint.text())
        self.assertEqual(dialog.next.text(), "Check and prepare")
        self.assertFalse(dialog.ready)
        with patch.object(QMessageBox, "exec", return_value=QMessageBox.Cancel) as ask:
            dialog.advance()
            ask.assert_called_once()
            self.assertIsNone(dialog.worker)
            self.assertFalse(dialog.ready)
        self.rows[key]["source_cached"] = True
        dialog.select(key)
        self.assertIn("reuse", dialog.hint.text())
        self.assertFalse(dialog.ready)

    def test_source_zip_shows_offline_action_for_original_without_startup_support(self):
        key = self.install("0.9.0", stock_target="vodka-0.9.0", support_available=False,
                           abi=0, pairing_status="not-authorized", dependency_status="missing",
                           error="No startup adapter", game="unconfigured")
        dialog = self.dialog()
        dialog.select(key)
        with patch.object(dialog, "prepare_player") as prepare, patch.object(dialog, "browse_folder") as browse:
            dialog.begin_setup()
            self.assertIn("edit projects offline", dialog.hint.text())
            self.assertNotIn("ABI", dialog.hint.text())
            self.assertEqual(dialog.next.text(), "Choose another folder")
            dialog.advance()
            prepare.assert_not_called()
            browse.assert_called_once()

    def test_settings_do_not_advertise_the_offline_reference_as_an_installation(self):
        from workspace import saved_runner_labels
        self.assertEqual(saved_runner_labels(runners.REFERENCE), [])
        key = self.install()
        self.assertEqual(saved_runner_labels(key), [runners.label(key)+"  ·  Selected"])
        ref = runners.directory(runners.REFERENCE)
        ref.mkdir(parents=True,exist_ok=True)
        save(ref/"multi-host.json",{})
        self.assertEqual(len(saved_runner_labels(key)),2)

    def test_settings_offer_readable_saved_choices_and_switch_back(self):
        from PySide6.QtWidgets import QDialog
        from workspace import saved_runner_labels
        first=self.install()
        other=self.install("0.9.0")
        labels=saved_runner_labels(first)
        self.assertTrue(any("vodka.exe" in name and "0.8.1" in name for name in labels))
        self.assertFalse(any(first[:8] in name for name in labels))
        runners.rename(other, "Test installation")
        self.assertIn("Test installation",saved_runner_labels(first))
        save(self.root/"active-runner.json",dict(profile=first))
        def pick(dialog):
            self.assertEqual(dialog.page,setup.SELECT)
            self.assertFalse(dialog.picker.isHidden())
            index=dialog.combo.findData(target)
            self.assertGreaterEqual(index,0)
            dialog.combo.setCurrentIndex(index)
            dialog.combo.activated.emit(index)
            return dialog.result()
        with patch("workspace.HOME",self.root), patch.object(runners,"detect"), \
                patch.object(QDialog,"exec",pick), patch.object(main.Studio,"start_job") as job:
            host=main.Studio()
            self.addCleanup(host.deleteLater)
            for target in (other,first):
                self.assertTrue(host.runner_dialog(saved=True))
                self.assertEqual(runners.active(),target)
            job.assert_not_called()

    def test_disconnected_saved_runner_has_location_and_recovery(self):
        key=self.install()
        self.rows.clear()
        self.host.runner_key=key
        d=setup.RunnerSetup(self.host,self.root,automatic=True)
        self.addCleanup(d.deleteLater)
        self.assertFalse(d.combo.isHidden())
        self.assertIn("Unavailable",d.combo.currentText())
        self.assertIn("vodka.exe",d.combo.currentText())
        self.assertIn("Reconnect",d.hint.text())
        self.assertEqual(d.next.text(),"Select runner folder…")
        self.assertFalse(d.finish.isEnabled())
        with patch.object(d,"browse_folder") as browse:
            d.next.click()
            browse.assert_called_once()

    def test_pending_player_is_distinct_from_stock_and_does_not_skip_consent(self):
        for eligible, version in ((False, "0.8.1"), (True, "0.9.0")):
            key = self.install(version, abi=0, player_eligible=eligible, pairing_status="not-authorized",
                               error="No verified synchronous startup adapter for this executable")
            d = setup.RunnerSetup(self.host, self.root, automatic=True)
            self.addCleanup(d.deleteLater)
            d.select(key)
            d.goto(setup.SELECT)
            self.assertFalse(d.finish.isEnabled())
            self.assertIn("Blocked", d.details.text())
            with patch.object(d, "prepare_player") as prepare, patch.object(d, "browse_folder") as browse:
                if eligible:
                    self.assertIn("activation pending", d.details.text())
                    self.assertNotIn("ABI 0", d.details.text())
                    self.assertNotIn("No verified synchronous", d.details.text())
                    self.assertEqual(d.next.text(), "Check and prepare")
                    d.next.click()
                    prepare.assert_called_once_with(self.rows[key])
                    browse.assert_not_called()
                else:
                    self.assertIn("ABI 0", d.details.text())
                    self.assertIn("VISE alone", d.warning.text())
                    self.assertEqual(d.next.text(), "Choose another folder")
                    d.next.click()
                    browse.assert_called_once()
                    prepare.assert_not_called()

    def test_folder_selection_defers_abi_preparation(self):
        from PySide6.QtWidgets import QFileDialog
        key=self.install(abi=0,pairing_status="not-authorized")
        (runners.directory(key)/"multi-host.json").unlink()
        exe=Path(self.rows[key]["path"])
        d=self.dialog()
        d.goto(setup.SELECT)
        with patch.object(QFileDialog,"getExistingDirectory",return_value=str(exe.parent)), \
                patch.object(setup,"folder_candidates",return_value=([exe],[])):
            d.next.click()
            for _ in range(100):
                if d.worker is None:break
                QTest.qWait(20)
        self.assertEqual(d.key,key)
        self.assertEqual(d.next.text(),"Choose another folder")
        self.assertEqual(d.page,setup.SELECT)
        self.assertFalse(d.finish.isEnabled())

    def test_readable_source_without_hardlinks_keeps_resource_work_separate(self):
        key = self.install(abi=0,pairing_status="not-authorized")
        (runners.directory(key)/"multi-host.json").unlink()
        self.host.runner_key = key
        with patch.object(setup,"deployment_error",return_value="The shared filesystem has no hardlinks."):
            d = self.dialog()
            d.goto(setup.DATA)
            self.assertIn("Resources ready",d.resource_status.text())
            self.assertTrue(d.needs_overlay)
            self.assertTrue(d.next.isEnabled())
            d.advance()
            self.assertEqual(d.page,setup.PREPARE)
            self.assertEqual(d.task,"source")
            d.goto(setup.DATA)
            d.data_error = "Select original game files"
            d.render()
            self.assertTrue(d.next.isEnabled())

    def test_missing_runner_never_offers_download_or_build(self):
        key=self.install(abi=0,pairing_status="not-authorized")
        d=self.dialog()
        d.select(key)
        d.begin_setup()
        self.assertIsNone(d.worker)
        self.assertFalse(d.ready)
        self.assertEqual(d.next.text(),"Choose another folder")
        self.assertFalse(set(d.maintenance) & {"source","build","repair","update"})
        self.assertFalse(hasattr(d,"version"))

    def test_fresh_rescan_switch_and_recheck(self):
        d = self.dialog()
        self.assertEqual(d.page, setup.SELECT)
        self.assertFalse(d.finish.isEnabled())
        old = self.install("0.8.0")
        latest = self.install()
        with patch.object(runners, "detect") as detect:
            d.rescan()
            for _ in range(100):
                if d.worker is None:break
                QTest.qWait(20)
            detect.assert_not_called()
        self.assertEqual(d.key, latest)
        d.combo.setCurrentIndex(d.combo.findData(old))
        self.assertTrue(d.ready)
        self.assertEqual((d.key, d.page), (old, setup.SELECT))
        with patch.object(runners, "require", side_effect=ValueError("changed")), \
                patch.object(QMessageBox, "warning") as warn:
            d.advance()
            self.assertEqual((d.key,d.page), (old,setup.READY))
            warn.assert_called_once()
            self.assertEqual(d.result(), 0)

    def test_finish_activates_without_launch(self):
        from PySide6.QtWidgets import QDialog
        key = self.install()
        def finish(dialog):
            self.assertEqual(dialog.page,setup.READY)
            self.assertTrue(dialog.active.isHidden())
            self.assertEqual(dialog.finish.text(),"Finish")
            dialog.finish.click()
            return dialog.result()
        with patch("workspace.HOME",self.root), patch.object(runners,"detect"), \
                patch.object(QDialog,"exec",finish), patch.object(main.Studio,"start_job") as job:
            host = main.Studio()
            self.addCleanup(host.deleteLater)
            self.assertTrue(host.runner_dialog())
            self.assertEqual(runners.active(),key)
            job.assert_not_called()
            restarted = main.Studio()
            self.addCleanup(restarted.deleteLater)
            self.assertEqual(restarted.runner_key,key)
            next(a for a in restarted.menus["Build"].actions() if a.text()=="Launch Game").trigger()
            job.assert_called_once_with("launch")

    def test_prepare_environment_action(self):
        from vehicle_runtime import game_environment
        key=self.install()
        (runners.directory(key)/"multi-host.json").unlink()
        self.rows[key]["error"]="No isolated native game profile"
        self.host.runner_key=key
        d=self.dialog()
        self.assertEqual(d.task,"bind")
        def bind(*args, **kwargs):
            save(runners.directory(key)/"multi-host.json",dict(arguments=["run","game.exe"]))
            self.rows[key]["error"]=""
        with patch.object(game_environment,"plan",return_value=(self.root/"game.exe",self.root/"copy",0)), \
                patch.object(game_environment,"prepare",side_effect=bind) as prep, \
                patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):
            d.next.click()
            for _ in range(100):
                if d.worker is None:break
                QTest.qWait(20)
            prep.assert_called_once()
            self.assertEqual(d.page,setup.READY)
            self.assertTrue(d.finish.isEnabled())

    def test_ready_skips_setup_and_missing_resources_return_to_data(self):
        self.host.runner_key = self.install()
        d = self.dialog()
        self.assertEqual(d.page, setup.READY)
        self.assertTrue(d.advanced.isHidden())
        setup.resources.return_value = ("", "Reconnect drive")
        d.refresh_status()
        self.assertEqual(d.page, setup.DATA)
        self.assertIn("Reconnect", d.warning.text())
        self.assertFalse(d.finish.isEnabled())

    def test_local_runtime_failure_precedes_player_consent_and_download(self):
        for version, state, abi in (("0.9.0", "missing", 0), ("0.8.1", "unavailable", 1)):
            key = self.install(version, abi=abi, player_eligible=True, pairing_status="not-authorized",
                               error="No verified synchronous startup adapter for this executable",
                               dependency_status=state, runtime_missing=["shader-replace/a"],
                               runtime_recovery="Verify local shader-replace/a")
            d = setup.RunnerSetup(self.host, self.root, automatic=True)
            self.addCleanup(d.deleteLater)
            d.select(key)
            d.goto(setup.SELECT)
            with patch.object(d, "prepare_player") as prepare, patch.object(d, "browse_folder") as browse:
                d.begin_setup()
                self.assertIn("local runner files", d.warning.text())
                self.assertIn("shader-replace/a", d.details.text())
                self.assertNotIn("No verified synchronous", d.details.text())
                self.assertNotIn("Choose Check and prepare", d.details.text())
                self.assertEqual(d.next.text(), "Choose another folder")
                self.assertFalse(d.finish.isEnabled())
                d.next.click()
                browse.assert_called_once()
                prepare.assert_not_called()

    def test_incomplete_runtime_cannot_be_repaired_by_studio(self):
        key=self.install(dependency_status="missing")
        d=self.dialog()
        d.select(key)
        d.begin_setup()
        self.assertEqual(d.page,setup.SELECT)
        self.assertIsNone(d.worker)
        self.assertEqual(d.next.text(),"Choose another folder")
        self.assertFalse(d.finish.isEnabled())

    def test_reuse_requires_destination_match(self):
        target = self.rows[self.install(pairing_status="missing")]
        source = self.rows[self.install("0.8.0")]
        with patch.object(runners, "component_pair", return_value=({}, ["missing"])) as check:
            self.assertIsNone(setup.matching_components(target, self.rows))
            self.assertEqual(check.call_args.args[2], Path(target["path"]))
            check.return_value = ({}, [])
            self.assertEqual(setup.matching_components(target, self.rows), Path(source["path"]).parent)

    def test_automatic_existing_profile_finishes_after_strict_check(self):
        key = self.install()
        d = setup.RunnerSetup(self.host,self.root,automatic=True)
        self.addCleanup(d.deleteLater)
        d.goto(setup.SELECT)
        d.select(key)
        with patch.object(runners,"require") as require:
            d.begin_setup()
        require.assert_called_once_with(key)
        self.assertEqual(d.result(),2)

    def test_prepared_resources_without_encoder_or_diagnostics_do_not_start_build(self):
        key = self.install(runtime="Optional diagnostics off", player_eligible=True)
        d = self.dialog()
        d.select(key)
        d.goto(setup.SELECT)
        with patch("tools.setup_sources.encoder_path",return_value=self.root/"missing.exe"), \
                patch("tools.setup_sources.prepare_encoder") as build, \
                patch("resource_dialog.authorize_scan") as scan, patch.object(d,"prepare_player") as activation, \
                patch.object(runners,"require"):
            d.begin_setup()
            build.assert_not_called()
            scan.assert_not_called()
            activation.assert_not_called()
            self.assertTrue(d.ready)
            self.assertEqual(d.page,setup.READY)

    def test_automatic_setup_pauses_for_missing_game_and_unknown_profile(self):
        key = self.install()
        d = setup.RunnerSetup(self.host,self.root,automatic=True)
        self.addCleanup(d.deleteLater)
        d.goto(setup.SELECT)
        d.select(key)
        d.data_error = "Missing files"
        with patch.object(setup,"game_location",return_value=self.root), patch.object(d,"prepare_original") as prepare:
            d.begin_setup()
            self.assertEqual(d.page,setup.DATA)
            self.assertEqual(d.requested_folder,str(self.root))
            prepare.assert_not_called()
        d.previous()
        d.rows[key]["profile_id"]=None
        d.begin_setup()
        self.assertEqual(d.page,setup.SELECT)
        self.assertEqual(d.result(),0)

    def test_manual_game_location_replaces_stale_warnings_until_scanned(self):
        key = self.install()
        d = self.dialog()
        d.select(key)
        d.goto(setup.DATA)
        d.folder = ""
        d.data_error = "Select your original game folder to prepare resources."
        d.authorization.setEnabled(False)
        with patch("resource_dialog.set_authorization_scope", return_value=False), \
                patch("resource_dialog.authorize_scan") as scan:
            d.prepare_original(self.root)
            d.render()
            self.assertEqual(d.requested_folder, str(self.root.resolve()))
            self.assertEqual(d.warning.text(), "")
            self.assertIn("META/XML", d.resource_status.text())
            self.assertEqual(d.next.text(), "Use clear files only")
            self.assertIsNone(d.worker)
            scan.assert_not_called()
            d.resource_failure("Missing game files", "Details for the previous folder")
            self.assertIn("Missing game files", d.warning.text())
            d.prepare_original(self.root / "other")
            self.assertTrue(d.resource_details.isHidden())
            self.assertEqual(d.warning.text(), "")
            self.assertNotIn("previous folder", d.resource_notes)
            with patch.object(d, "prepare_original") as prepare:
                d.advance()
                prepare.assert_called_once_with(d.requested_folder)

    def test_protected_startup_offers_export_instead_of_repeating_scan(self):
        from unittest.mock import Mock
        key=self.install()
        d=self.dialog()
        d.select(key)
        d.goto(setup.DATA)
        d.requested_folder=str(self.root)
        d.authorization.setEnabled(False)
        d.worker=Mock(error="",result=({"title":"game.exe","catalog":"catalog"},[setup.EXPORT_REQUIRED]))
        d.original_prepared()
        self.assertIn("ccs_core_vehicle_nonrpf.meta",d.warning.text())
        self.assertEqual(d.next.text(),"Select META/XML file…")
        self.assertTrue(d.next.isEnabled())
        self.assertTrue(d.resource_manual.isHidden())
        with patch.object(setup.QFileDialog,"getOpenFileName",return_value=("","")) as pick, \
                patch.object(d,"prepare_original") as prepare:
            d.next.click()
            pick.assert_called_once()
            prepare.assert_not_called()
            self.assertTrue(d.needs_export())
            pick.return_value=("verified.xml","")
            d.next.click()
            prepare.assert_called_once_with(d.requested_folder,manual="verified.xml")
        d.choose_resource_source()
        self.assertFalse(d.needs_export())
        self.assertFalse(d.resource_manual.isHidden())
        self.assertEqual(d.next.text(),"Use clear files only")

    def test_launcher_reference_requires_same_executable(self):
        key = self.install()
        row = self.rows[key]
        runner = Path(row["path"])
        settings = runner.parent/"launcher-config.json"
        with patch("vehicle_runtime.launcher_link.stock_path",return_value=None):
            save(settings,dict(paths=dict(larpExe=str(runner),gameDir=str(self.root))))
            self.assertEqual(setup.game_location(row),self.root)
            save(settings,dict(paths=dict(larpExe=str(settings),gameDir=str(self.root))))
            self.assertIsNone(setup.game_location(row))
