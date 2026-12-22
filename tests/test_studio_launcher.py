"""Source-launcher tests run without installing packages or touching user settings."""
from pathlib import Path
import runpy
import subprocess
import unittest
from unittest.mock import patch


class StudioDiscovery(unittest.TestCase):
    def test_windows_selection(self):
        subprocess.run(["powershell.exe","-NoProfile","-File",
                        str(Path(__file__).with_name("studio_discovery.ps1"))],check=True)


class GraphicalStarter(unittest.TestCase):
    def setUp(self):
        scope = runpy.run_path(str(Path(__file__).resolve().parents[1]/"Start Vehicle Forge.pyw"))
        self.install = scope["install_components"]

    def test_explicit_local_folder_never_falls_back_to_download(self):
        folder = Path("Üser [files]")
        with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0)) as run:
            self.install("python", "lock", lambda _:None, folder)
            args = run.call_args.args[0]
            self.assertIn("--no-index", args)
            self.assertNotIn("--index-url", args)
            self.assertIn(folder.resolve().as_uri(), args)
            self.assertIn("--require-hashes", args)
            self.assertIn("--only-binary=:all:", args)
            self.assertEqual(args[-2:], ("-r", "lock"))

    def test_unresponsive_download_offers_recovery_and_enforces_pins(self):
        with patch("subprocess.run", side_effect=subprocess.TimeoutExpired("pip", 420)) as run:
            with self.assertRaisesRegex(ValueError, "offline"):
                self.install("python", "lock", lambda _:None)
            self.assertIn("--require-hashes", run.call_args.args[0])
            self.assertGreater(run.call_args.kwargs["timeout"], 0)
