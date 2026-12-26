"""Verify the ZIP contract without executing downloaded content or contacting upstream."""
from pathlib import Path
import io
import os
import ssl
import tempfile
import unittest
from unittest.mock import patch
import urllib.error
import zipfile

from tools import check_bundle, encoder_release as pin, setup_sources as setup
from vehicle_runtime import player


class IncludedEncoderTests(unittest.TestCase):
    def setUp(self):
        # Exercise the synthetic Windows contract on either CI host. The platform
        # rejection path has independent tests in test_runner_platform/build_preflight.
        self.enterContext(patch("vehicle_runtime.platform_support.IS_WINDOWS", True))
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.enterContext(patch.dict(os.environ, LOCALAPPDATA=str(self.root)))
        self.probe = self.enterContext(patch("vehicle_runtime.helper_status.capabilities",
                                            return_value={"textureOnly": True, "protectedReader": False}))

    def test_image_helper_does_not_import_optional_microsoft_runtime(self):
        image = (setup.ROOT / pin.PACKAGE).read_bytes().lower()
        for dll in (b"vcruntime140.dll", b"vcruntime140_1.dll", b"msvcp140.dll", b"api-ms-win-crt-"):
            self.assertFalse(dll in image, dll)

    def test_source_pin_survives_git_archive_line_endings(self):
        files = [setup.SOURCE / "Cargo.lock", setup.SOURCE / "Cargo.toml",
                 *(setup.SOURCE / "src").rglob("*.rs")]
        for path in files:
            self.assertNotIn(b"\r\n", path.read_bytes(), str(path))
        self.assertEqual(setup.build_id(), pin.SOURCE_ID)

    def test_auto_setup_then_offline_reuse_and_repair(self):
        self.assertEqual(setup.build_id(), pin.SOURCE_ID)
        with patch.object(setup, "build_environment", side_effect=AssertionError):
            cached = setup.prepare_included()
            self.assertTrue(setup.image_only())
            self.assertEqual(setup.digest(cached), pin.SHA256)
            with patch.object(setup, "ROOT", self.root):
                self.assertEqual(setup.prepare_included(), cached)
            cached.write_bytes(b"damaged")
            self.assertFalse(setup.encoder_ready())
            self.assertEqual(setup.prepare_included(), cached)
            self.assertTrue(setup.encoder_ready())

    def test_missing_or_changed_sources_leave_local_build_available(self):
        with patch.object(setup, "ROOT", self.root):
            self.assertIsNone(setup.prepare_included())
        with patch.object(setup, "build_id", return_value="changed"):
            self.assertIsNone(setup.prepare_included())
        self.probe.assert_not_called()

    def test_reject_modified_distribution_before_execution(self):
        bad = self.root / pin.PACKAGE
        bad.parent.mkdir(parents=True)
        bad.write_bytes(bytes(pin.SIZE))
        with patch.object(setup, "ROOT", self.root), self.assertRaisesRegex(ValueError, "verification"):
            setup.prepare_included()
        self.probe.assert_not_called()
        self.probe.return_value = {"protectedReader": True}
        with self.assertRaises(ValueError):
            setup.prepare_included()
        self.assertFalse(setup.encoder_ready())

    def test_zip_exception_requires_correct_path_hash_and_rust_sources(self):
        def check(name, data, message):
            archive = self.root/"sample.zip"
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("vehicle-forge-main/" + name, data)
            with self.assertRaisesRegex(ValueError, message):
                check_bundle.verify(archive)
        binary = (setup.ROOT / pin.PACKAGE).read_bytes()
        for path in check_bundle.ENCODER_NOTICES:
            check(path, b"placeholder", "Unreviewed encoder notice")
            check(path, (setup.ROOT/path).read_bytes(), "Rust sources")
        check("unreviewed.exe", binary, "Unexpected binary")
        check(pin.PACKAGE, binary[:-1] + bytes([binary[-1] ^ 1]), "Unverified")
        check(pin.PACKAGE, binary, "Rust sources")


class SecureDownloadTests(unittest.TestCase):
    def test_windows_certificate_retry_keeps_pin_and_cancellation(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work).resolve()
            data = b"synthetic bundle"
            src = folder/"test"
            src.write_bytes(data)
            self.enterContext(patch.object(player, "cache_base", return_value=folder/"cache"))
            self.enterContext(patch.object(player, "OFFLINE", folder/"empty"))
            self.enterContext(patch.object(player, "SIZE", len(data)))
            self.enterContext(patch.object(player, "PIN", player.digest(src)))
            fetch = self.enterContext(patch("urllib.request.urlopen"))
            retry = self.enterContext(patch.object(player, "_windows_download"))
            fetch.side_effect = urllib.error.URLError(TimeoutError())
            with self.assertRaises(urllib.error.URLError):
                player.fetch(lambda _: None, lambda: False)
            retry.assert_not_called()
            fetch.side_effect = urllib.error.URLError(ssl.SSLCertVerificationError())
            if os.name != "nt":
                with self.assertRaises(urllib.error.URLError):
                    player.fetch(lambda _: None, lambda: False)
                retry.assert_not_called()
                return
            for bad in (bytes(len(data)), data[:-1]):
                retry.side_effect = lambda path, cancel: path.write_bytes(bad)
                with self.assertRaisesRegex(ValueError, "verification"):
                    player.fetch(lambda _: None, lambda: False)
                self.assertFalse((folder/"cache"/player.ASSET).exists())
            retry.side_effect = lambda path, cancel: path.write_bytes(data)
            cancel = iter([False, True])
            with self.assertRaises(InterruptedError):
                player.fetch(lambda _: None, lambda: next(cancel))
            self.assertEqual(player.fetch(lambda _: None, lambda: False).read_bytes(), data)

    def test_response_stream_limit(self):
        with tempfile.TemporaryDirectory() as work, patch.object(player, "SIZE", 2):
            with self.assertRaises(ValueError):
                player._save_response(io.BytesIO(b"abc"), Path(work)/"body", lambda: False)
