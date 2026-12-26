"""Only the pinned, reproducible Windows entry point is eligible for the ZIP."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import zipfile

from tools import check_bundle as bundle

ROOT = Path(__file__).resolve().parents[1]


class EntryTests(unittest.TestCase):
    def test_exact_starter_and_inputs(self):
        for name, digest in {**bundle.STARTER_INPUTS, bundle.STARTER: bundle.STARTER_SHA256}.items():
            with self.subTest(path=name):
                self.assertEqual(hashlib.sha256((ROOT / name).read_bytes()).hexdigest(), digest)
        data = (ROOT / bundle.STARTER).read_bytes()
        with tempfile.TemporaryDirectory() as folder:
            archive = Path(folder) / "candidate.zip"
            for name, content, error in (
                (bundle.STARTER, data[:-1] + bytes([data[-1] ^ 1]), "Unverified"),
                ("tools/studio_entry.c", b"unreviewed", "starter input"),
                ("tools/" + bundle.STARTER, data, "Unexpected binary"),
                (bundle.STARTER.lower(), data, "Unexpected binary"),
                ("./" + bundle.STARTER, data, "misplaced"),
            ):
                with self.subTest(name=name):
                    with zipfile.ZipFile(archive, "w") as out:
                        out.writestr("vehicle-forge-main/" + name, content)
                    with self.assertRaisesRegex(ValueError, error):
                        bundle.verify(archive)

    @unittest.skipUnless(os.name == "nt", "Executes a Windows PE")
    def test_starter_uses_own_directory_and_rejects_arbitrary_arguments(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "München (Test) & Files!"
            root.mkdir()
            entry = root / bundle.STARTER
            shutil.copyfile(ROOT / bundle.STARTER, entry)
            (root / "Start Vehicle Forge.cmd").write_bytes(
                b'@if "%~1"=="--verify-offline" exit /b 42\r\n@exit /b 2\r\n')
            def run(arg):
                return subprocess.run([entry, arg], cwd=folder, timeout=15).returncode
            self.assertEqual(run("--verify-offline"), 42)
            self.assertEqual(run("--verify-offline & exit /b 13"), 87)
