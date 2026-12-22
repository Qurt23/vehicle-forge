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
        for p in (patch.object(runners, "HOME", self.root),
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
        self.assertEqual(d.next.text(),"Continue")
        d.next.click()
        self.assertEqual(d.page,setup.DATA)
        d.next.click()
        self.assertEqual(d.page,setup.PREPARE)
        self.assertEqual(d.next.text(),"Prepare")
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

    def test_missing_tools_dialog_recheck_and_progress(self):
        from PySide6.QtWidgets import QDialog, QPushButton
        from PySide6.QtCore import QTimer
        import time
        from tools import setup_sources
        stock=self.install("0.8.0",abi=0,pairing_status="not-authorized")
        self.host.runner_key=stock
        d=self.dialog()
        d.advance()
        d.advance()
        self.assertEqual(d.page,setup.PREPARE)
        self.assertEqual(d.progress.value(),0)
        def recheck(dialog):
            self.assertEqual(dialog.windowTitle(),"Install required development tools")
            controls={b.text():b for b in dialog.findChildren(QPushButton)}
            self.assertIn("Open Git download",controls)
            controls["Recheck tools"].click()
            return dialog.result()
        with patch.object(setup_sources,"missing_build_tools",side_effect=[[("Git","Install Git","https://git-scm.com/download/win")],[]]), \
                patch.object(QDialog,"exec",recheck):
            self.assertTrue(d.check_build_tools())
        d.complete("sources","tools")
        d.show_operation("Building the runner")
        self.assertEqual(d.progress.value(),2)
        self.assertIn("2 of 6",d.completed.text())
        self.assertEqual(d.operation.text(),"Building the runner")
        self.assertIn("Source files",d.completed.text())
        # The GUI event loop remains active while filesystem preparation runs.
        ticks=[]
        d.set_busy("Checking files")
        d.worker=setup.Work(d,lambda:time.sleep(.12))
        timer=QTimer(d)
        timer.timeout.connect(lambda:ticks.append(True))
        timer.start(10)
        d.worker.start()
        QTest.qWait(180)
        timer.stop()
        d.worker.wait()
        d.worker.deleteLater()
        d.worker=None
        d.set_busy("")
        self.assertGreater(len(ticks),0)

    def test_stock_preparation_chains_to_game_binding(self):
        from vehicle_runtime import game_environment
        stock=self.install("0.8.0",abi=0,pairing_status="not-authorized")
        (runners.directory(stock)/"multi-host.json").unlink()
        self.rows[stock]["error"]="No verified startup adapter"
        self.host.runner_key=stock
        d=self.dialog()
        d.advance()
        self.assertEqual(d.page,setup.DATA)
        d.advance()
        self.assertEqual(d.page,setup.PREPARE)
        def built():
            self.rows[stock].update(abi=1,pairing_status="verified",
                                    error="No isolated native game profile")
            d.select(stock)
        def bind(*args,**kwargs):
            save(runners.directory(stock)/"multi-host.json",dict(arguments=["run","game.exe"]))
            self.rows[stock]["error"]=""
        with patch.object(d,"prepare_source",side_effect=built) as build, \
                patch.object(game_environment,"plan",return_value=(self.root/"game.exe",self.root/"copy",0)), \
                patch.object(game_environment,"prepare",side_effect=bind) as prep, \
                patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):
            d.next.click()
            for _ in range(100):
                if d.page==setup.READY:break
                QTest.qWait(20)
            build.assert_called_once()
            prep.assert_called_once()
            self.assertEqual(d.page,setup.READY)
            self.assertTrue(d.finish.isEnabled())

    def test_advanced_page_keeps_footer_on_screen_and_retries_only_missing_source(self):
        from PySide6.QtCore import Qt
        key = self.install(abi=0,pairing_status="not-authorized")
        d = self.dialog()
        d.setAttribute(Qt.WA_DontShowOnScreen)
        d.select(key)
        d.goto(setup.PREPARE)
        d.show()
        area = d.screen().availableGeometry()
        d.move(area.left(), area.bottom()-85)
        d.toggle()
        self.app.processEvents()
        self.assertLessEqual(d.frameGeometry().bottom(),area.bottom())
        d.vise_source=self.root/"existing"
        with patch.object(d,"run_preparation") as retry, patch.object(
                setup.QFileDialog,"getExistingDirectory",side_effect=["",str(self.root)]):
            d.retry_local_source("vodka-0.8.1")
            retry.assert_not_called()
            d.retry_local_source("vodka-0.8.1")
            retry.assert_called_once()
            self.assertEqual(d.source_folder,self.root)
            self.assertEqual(d.vise_source, self.root/"existing")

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
            detect.assert_called_once_with(auto_select=False)
        self.assertEqual(d.key, latest)
        d.combo.setCurrentIndex(d.combo.findData(old))
        d.advance()
        self.assertEqual(d.page,setup.DATA)
        d.advance()
        self.assertEqual(d.page,setup.PREPARE)
        d.advance()
        self.assertEqual((d.key, d.page), (old, setup.READY))
        with patch.object(runners, "require", side_effect=ValueError("changed")), \
                patch.object(QMessageBox, "warning") as warn:
            d.finish.click()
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
        d.advance()
        self.assertEqual(d.page,setup.DATA)
        self.assertEqual(d.next.text(),"Continue")
        d.advance()
        self.assertEqual(d.page,setup.PREPARE)
        self.assertEqual(d.next.text(),"Prepare")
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

    def test_failed_runtime_preparation_can_retry(self):
        self.host.runner_key = self.install(dependency_status="missing")
        save(self.root/"0.8.1"/"pairing-report.json", dict(mismatches=["fixture"]))
        d = self.dialog()
        d.advance()
        d.advance()
        self.assertEqual(d.page, setup.PREPARE)
        with patch("tools.build_runner.repair_runtime", side_effect=ValueError("missing source")), \
                patch.object(QMessageBox, "question", return_value=QMessageBox.Yes), \
                patch.object(QMessageBox, "warning") as warn:
            d.advance()
            for _ in range(100):
                if d.worker is None:
                    break
                QTest.qWait(20)
            self.assertIn("missing source", str(warn.call_args))
            self.assertTrue(d.next.isEnabled())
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

    def test_fresh_studio_restores_missing_reader_without_reauthorizing_a_scan(self):
        key = self.install()
        d = self.dialog()
        d.select(key)
        d.goto(setup.SELECT)
        d.folder = str(self.root)
        d.data_error = "Missing reader"
        with patch.object(setup.game_resources,"has_index",return_value=True), \
                patch("tools.setup_sources.encoder_path",return_value=self.root/"missing.exe"), \
                patch.object(setup,"check_build_tools",return_value=True), \
                patch("tools.setup_sources.prepare_encoder") as build, \
                patch("resource_dialog.authorize_scan") as scan, patch.object(d,"resume_setup") as resume:
            setup.resources.return_value = (str(self.root),"")
            d.begin_setup()
            d.worker.wait()
            self.app.processEvents()
            build.assert_called_once()
            scan.assert_not_called()
            resume.assert_called_once()
            self.assertFalse(d.data_error)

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
