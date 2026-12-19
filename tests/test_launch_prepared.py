import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from project import save
from vehicle_runtime import reference_host as host
from vehicle_runtime.package_status import revision

class LaunchPrepared(unittest.TestCase):
    def test_stage_only_when_pending_and_reject_running(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            provider=base/"provider"
            provider.mkdir()
            save(base/"multi-host.json",dict(root=tmp,provider="provider",lastBody="abc"))
            row={"modelId":"example"}
            with patch.object(host.runners,"require",return_value=base), patch.object(host,"idle") as idle, patch("vehicle_runtime.library.discover",return_value=[row]), patch.object(host,"stage") as stage, patch.object(host,"launch",return_value=42) as launch:
                self.assertEqual(host.launch_prepared("profile"),42)
                stage.assert_called_once_with("profile")
                stage.reset_mock()
                save(provider/"index.json",dict(body="abc",models=["example"],revisions={"example":revision(row)}))
                self.assertEqual(host.launch_prepared("profile"),42)
                stage.assert_not_called()
                launch.reset_mock()
                idle.side_effect=ValueError("Close the test host first")
                with self.assertRaises(ValueError):
                    host.launch_prepared("profile")
                launch.assert_not_called()
    def test_incomplete_configuration(self):
        with patch.object(host.runners,"require",side_effect=ValueError("Missing component")):
            with self.assertRaisesRegex(ValueError,"Missing component"):
                host.launch_prepared("profile")
