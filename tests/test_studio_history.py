import errno
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_package_status import fixture
from vehicle_runtime import library, studio_history as history, reference_host as host
from vehicle_runtime.package_status import revision


class UpdateRecovery(unittest.TestCase):
    def test_busy_library_reports_recovery_and_can_be_reopened(self):
        with tempfile.TemporaryDirectory() as root, patch.object(library,"HOME",Path(root).resolve()):
            with library.locked():
                # Non-blocking flock reports EAGAIN on Linux. Windows uses EACCES.
                with self.assertRaises(PermissionError if library.IS_WINDOWS else BlockingIOError) as busy:
                    with library.locked():
                        self.fail("Concurrent write permitted")
                if library.IS_WINDOWS:
                    self.assertRegex(str(busy.exception), "vehicle library.*retry")
                    self.assertIsInstance(busy.exception.__cause__, PermissionError)
                else:
                    self.assertEqual(busy.exception.errno, errno.EAGAIN)
            # Verify the recovery message for a permission denial on both platforms.
            lock_call = "msvcrt.locking" if library.IS_WINDOWS else "fcntl.flock"
            with patch(lock_call, side_effect=PermissionError("restricted")):
                with self.assertRaisesRegex(PermissionError, "vehicle library.*retry") as denied:
                    with library.locked():
                        self.fail("Lock denial ignored")
                self.assertIsInstance(denied.exception.__cause__, PermissionError)
            # Errors inside the transaction must not be presented as lock contention.
            with self.assertRaisesRegex(PermissionError,"package file"):
                with library.locked():
                    raise PermissionError("package file")
            with library.locked():
                pass
            with patch.object(Path,"open",side_effect=PermissionError("restricted")):
                with self.assertRaisesRegex(PermissionError,"write access"):
                    with library.locked():
                        self.fail("Read-only library accepted")

    def test_reinstall_keeps_project_only_for_identical_profile_and_revision(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root).resolve()
            other = base / "second"
            other.mkdir()
            owner = history.key_for(base / "source.vehicle")
            second = history.key_for(base / "second.vehicle")
            rev = revision({"modelId": "example", "version": "1"})
            newer = revision({"modelId": "example", "version": "2"})
            history.record(base, "example", owner, rev)
            history.record(base, "example", None, rev)
            self.assertTrue(history.owns(base, "example", owner, rev))
            history.record(other, "example", None, rev)
            self.assertFalse(history.owns(other, "example", owner, rev))
            history.record(base, "example", second, rev)
            self.assertTrue(history.owns(base, "example", second, rev))
            history.record(base, "example", None, newer)
            self.assertFalse(history.owns(base, "example", second, newer))
            history.record(base, "example", None, rev)
            self.assertFalse(history.owns(base, "example", second, rev))

    def test_ownership_revision_backup_and_restore(self):
        with tempfile.TemporaryDirectory() as root:
            base=Path(root)
            folder=base/"Installed"
            folder.mkdir()
            source=folder/"example"
            row=fixture(source)
            expected=revision(row)
            project=history.key_for(base/"my project.vehicle")
            self.assertFalse(history.owns(base,"example",project,expected))
            history.record(base,"example",project,expected)
            self.assertTrue(history.owns(base,"example",project,expected))
            self.assertFalse(history.owns(base,"example",project,"changed"))
            self.assertFalse(history.owns(base,"example","different",expected))
            with self.assertRaises(ValueError):
                history.backup(base,"example","changed")
            backup=history.backup(base,"example",expected)
            self.assertEqual(library.check_build(backup),row)
            self.assertEqual([row],list(library.discover(base)))
            _,selection=history.saved_packages(base,True)[0]
            self.assertEqual(history.saved_path(base,selection),backup)
            with self.assertRaises(ValueError):
                history.saved_path(base,dict(selection,folder=".."))
            (source/"unrelated.txt").write_text("keep")
            with self.assertRaises(ValueError):
                history.backup(base,"example",expected)
            self.assertTrue((source/"unrelated.txt").exists())

    def test_verified_startup_skips_current_and_rechecks_after_staging(self):
        with patch.object(host,"snapshot_current",side_effect=[True,False,True,False,False]), \
                patch.object(host,"stage") as stage:
            host.prepare_startup("profile",verify=True)
            stage.assert_not_called()
            host.prepare_startup("profile",verify=True)
            stage.assert_called_once_with("profile")
            with self.assertRaisesRegex(ValueError,"verification"):
                host.prepare_startup("profile",verify=True)
