"""Source-launcher tests run without installing packages or touching user settings."""
from pathlib import Path
import runpy
import os
import subprocess
import unittest
from unittest.mock import patch


@unittest.skipUnless(os.name == "nt", "Windows PowerShell discovery")
class StudioDiscovery(unittest.TestCase):
    def test_windows_selection(self):
        subprocess.run(["powershell.exe","-NoProfile","-File",
                        str(Path(__file__).with_name("studio_discovery.ps1"))],check=True)


class GraphicalStarter(unittest.TestCase):
    def test_shortcut_uses_the_same_command_file(self):
        launcher = Path(__file__).resolve().parents[1]/"Start Vehicle Forge.pyw"
        with patch("os.startfile", create=True) as start:
            scope = runpy.run_path(str(launcher))
            start.assert_not_called()
            scope["main"]()
            start.assert_called_once_with(launcher.with_suffix(".cmd"))

    def test_explicit_local_folder_never_falls_back_to_download(self):
        import hashlib
        import tempfile
        from tools import bootstrap
        with tempfile.TemporaryDirectory() as tmp, patch.object(bootstrap, "urlopen") as network:
            cache = Path(tmp).resolve()/"Üser [files]"
            (cache/"wheels").mkdir(parents=True)
            data = b"fixture"
            pin = hashlib.sha256(data).hexdigest()
            with patch.object(bootstrap, "CACHE", cache):
                name = cache/"wheels"/"demo-1.0-py3-none-any.whl"
                for wrong in (name, name.with_suffix(".zip")):
                    wrong.write_bytes(b"wrong" if wrong == name else data)
                with self.assertRaisesRegex(ValueError, "offline"):
                    bootstrap.wheel("demo", "1.0", pin, offline=True)
                name.write_bytes(data)
                self.assertEqual(bootstrap.wheel("demo", "1.0", pin, offline=True), name)
                self.assertEqual(bootstrap.wheel("demo", "1.0", pin), name)
                network.assert_not_called()

    def test_windows_probe_publishes_receipt_without_moving_loaded_dlls(self):
        import tempfile
        from tools import bootstrap
        with tempfile.TemporaryDirectory() as tmp, patch.object(bootstrap,"CACHE",Path(tmp).resolve()), \
                patch.object(bootstrap,"pins",return_value=[]), patch.object(Path,"rename",side_effect=PermissionError):
            seen = []
            def probe(directory):
                if not directory:
                    return False
                seen.append((directory,(directory/".verified").exists()))
                return True
            with patch.object(bootstrap,"probe",side_effect=probe):
                site = bootstrap.prepare(offline=True)
                self.assertEqual(bootstrap.prepare(offline=True),site)
            self.assertEqual(seen,[(site,False),(site,True)])
            (site/"extra.dll").write_bytes(b"bad")
            with patch.object(bootstrap,"probe",return_value=False):
                with self.assertRaisesRegex(ValueError,"load its libraries"):
                    bootstrap.prepare(offline=True)
            self.assertEqual(list(Path(tmp).resolve().glob("studio-*")),[site])

    def test_unresponsive_download_offers_recovery_and_enforces_pins(self):
        import tempfile
        from tools import bootstrap
        with tempfile.TemporaryDirectory() as tmp, patch.object(bootstrap, "CACHE", Path(tmp).resolve()), \
                patch.object(bootstrap, "healthy", return_value=False), \
                patch.object(bootstrap, "urlopen", side_effect=TimeoutError) as network:
            with self.assertRaisesRegex(ValueError, "offline"):
                bootstrap.prepare()
            self.assertGreater(network.call_args.kwargs["timeout"], 0)
            for name, version, checksum in bootstrap.pins():
                self.assertRegex(checksum, r"^[0-9a-f]{64}$")
            self.assertFalse(list(Path(tmp).glob("studio-*")))
