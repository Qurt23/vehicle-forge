import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vehicle_runtime import runners
from vehicle_runtime.runner_selection import preferred, versions, version_hint


class Selection(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve() / "VehicleForge"
        self.home.mkdir()
        for stub in (patch.object(runners, "HOME", self.home),
                     patch.object(Path, "home", return_value=self.home.parent),
                     patch.dict("os.environ", {"APPDATA": str(self.home.parent)})):
            stub.start()
            self.addCleanup(stub.stop)

    def test_prefer_complete_standard_release_and_preserve_manual_choice(self):
        installs = {}
        for profile in ("vodka-072", "vodka-0.8.1", "pascalvodka-0.9.10"):
            exe = self.home/"RunnerBuilds"/profile/"evaluation-pair/vodka.exe"
            exe.parent.mkdir(parents=True)
            exe.write_bytes(profile.encode())
            installs[profile] = exe
        def status(key, **kwargs):
            if key == runners.REFERENCE:
                raise FileNotFoundError
            return dict(profile_id=runners.executable(key).read_text(), abi=1,
                        pairing_status="verified", dependency_status="available", error="")
        with patch.object(runners, "inspect", side_effect=status):
            runners.detect()
            self.assertEqual(runners.executable(runners.active()), installs["vodka-0.8.1"])
            old = runners.add(installs["vodka-072"])
            runners.save(self.home/"active-runner.json", {"profile": old})
            runners.detect()
            self.assertEqual(runners.active(), old)
            self.assertEqual(len(runners.profiles()), 4)
            self.assertIsNone(preferred({"broken": dict(status(old), dependency_status="missing")}))
            self.assertIsNone(preferred({"bad": dict(status(old), pairing_status="mismatch")}))

    def test_untrusted_report_is_only_a_hint(self):
        self.assertEqual(versions()[0], "vodka-0.8.1")
        exe = self.home/"evaluation-pair/vodka.exe"
        exe.parent.mkdir()
        exe.write_bytes(b"unknown")
        key = runners.add(exe)
        fingerprint = runners.digest(exe)
        self.assertIn("unverified", version_hint(exe, fingerprint))
        runners.save(self.home/"pairing-report.json", dict(hostSha256=fingerprint,
                     runner="vodka-0.8.1", upstreamRevision=runners.RUNNER_PROFILES["vodka-0.8.1"][0]))
        self.assertIn("Unverified build report", version_hint(exe, fingerprint))
        self.assertIsNone(runners.inspect(key)["profile_id"])
        self.assertEqual(runners.inspect(key)["abi"], 0)

    def test_redetection_after_in_place_profile_upgrade(self):
        old = self.home/"vodka.exe"
        new = self.home/"another.exe"
        old.touch()
        new.touch()
        key = runners.add(old)
        runners.save(runners.directory(key)/"runner.json", dict(executable=str(new)))
        other = runners.add(old)
        self.assertNotEqual(other, key)
        self.assertEqual(runners.executable(key), new)
        self.assertEqual(runners.add(old), other)
