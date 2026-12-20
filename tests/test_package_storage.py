import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

from test_package_status import fixture
from vehicle_runtime import library, package_storage as storage
import project_library


class PackageStorage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        # Windows CI may supply TEMP through an 8.3 alias.
        root = Path(tmp.name).resolve(strict=True)
        self.home = root/"VehicleForge"
        self.base = self.home/"Runners"/("a"*24)/"VehicleForge"
        self.output = root/"packages"
        self.projects = self.home/"Projects"
        self.build = self.home/"Builds"/"job"
        for folder in (self.build, self.projects, self.output, self.home/"Installed", self.base/"Installed"):
            folder.mkdir(parents=True)
        self.row = fixture(self.build/"native")
        fixture(self.base/"Installed"/"example")
        self.enterContext(patch.object(library,"HOME",self.home))

    def switch(self, migrate=True):
        storage.configure(self.home,self.output,self.projects,migrate=migrate)

    @patch("native_preflight.check_package")
    def test_move_preserves_profiles_and_originals(self, native):
        self.switch()
        self.assertEqual(storage.builds(self.home),self.output)
        self.assertEqual(library.check_build(self.output/"job/native"),self.row)
        self.assertEqual(list(library.discover(self.base)),[self.row])
        self.assertTrue(storage.installed(self.base).is_relative_to(self.output))
        self.assertEqual(list(library.discover(self.home)),[])
        library.publish("example",self.output/"job/native",self.home)
        library.publish("example",base=self.base)
        self.assertEqual(list(library.discover(self.home)),[self.row])
        self.assertEqual(list(library.discover(self.base)),[])
        self.assertEqual(library.check_build(self.base/"Installed/example"),self.row)
        with self.assertRaises(ValueError):
            project_library.validate(self.output,self.home)

    def test_no_copy_and_disconnected(self):
        self.switch(False)
        self.assertEqual(storage.installed(self.base),self.base/"Installed")
        self.output.rename(self.output.with_name("offline"))
        with self.assertRaises(ValueError):
            storage.builds(self.home,write=True)
        with self.assertRaises(OSError):
            list(library.discover(self.home))
        self.assertFalse(self.output.exists())

    def test_failure_does_not_activate(self):
        with patch.object(storage.shutil,"disk_usage",return_value=SimpleNamespace(free=2)):
            with self.assertRaisesRegex(ValueError,"Insufficient"):
                self.switch()
        with patch.object(storage.tempfile,"NamedTemporaryFile",side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                self.switch()
        (self.build/"native/example.zft").write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError,"Invalid resource"):
            self.switch()
        self.assertEqual(storage.builds(self.home),self.home/"Builds")

    def test_reset_and_new_profile(self):
        self.switch(False)
        new = self.home/"Runners"/("b"*24)/"VehicleForge"
        (new/"Installed").mkdir(parents=True)
        self.assertTrue(storage.installed(new).is_relative_to(self.output))
        storage.configure(self.home,self.home/"Builds",self.projects,migrate=True)
        self.assertEqual(storage.builds(self.home),self.home/"Builds")
        self.assertEqual(list(library.discover(self.base)),[self.row])
        self.assertEqual(list(library.discover(new)),[])

    def test_existing_destination_untouched(self):
        (self.output/"job").write_text("keep")
        with self.assertRaises(ValueError):
            self.switch()
        self.assertEqual((self.output/"job").read_text(),"keep")
        self.assertEqual(storage.installed(self.base),self.base/"Installed")
