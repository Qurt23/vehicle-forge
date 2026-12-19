import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import project
import project_library as lib

class ProjectLibrary(unittest.TestCase):
    def test_persistence_copy_and_missing_drive(self):
        with tempfile.TemporaryDirectory() as tmp:
            home=Path(tmp)/"home"
            old=home/"Projects"
            old.mkdir(parents=True)
            new=Path(tmp)/"library"
            new.mkdir()
            source=old/"car"
            source.mkdir()
            (source/"body.glb").write_bytes(b"fixture")
            project.save(source/"import.vehicle",{"source":"body.glb"})
            project.save(old/"absolute.vehicle",{"source":str(source/"body.glb")})
            from hashlib import sha256
            thumbs=home/"Thumbnails"
            thumbs.mkdir()
            thumbnail=lambda p:thumbs/(sha256(str(p.absolute()).casefold().encode()).hexdigest()+".png")
            thumbnail(old/"absolute.vehicle").write_bytes(b"thumbnail")
            lib.migrate(old,new,home)
            self.assertEqual(thumbnail(new/"absolute.vehicle").read_bytes(),b"thumbnail")
            lib.configure(home,new)
            self.assertEqual(lib.require(home),new.resolve())
            self.assertEqual(project.load(new/"car/import.vehicle")["source"],"body.glb")
            self.assertEqual(project.load(new/"absolute.vehicle")["source"],str((new/"car/body.glb").resolve()))
            self.assertEqual(project.load(old/"absolute.vehicle")["source"],str(source/"body.glb"))
            with self.assertRaises(ValueError):
                lib.migrate(old,new,home)
            with patch.object(project,"HOME",home):
                self.assertEqual(project.project_directory(),new.resolve())
            new.rename(new.with_name("disconnected"))
            with self.assertRaisesRegex(ValueError,"library unavailable"):
                lib.require(home)
            with patch("project_library.tempfile.NamedTemporaryFile",side_effect=PermissionError("read only")):
                with self.assertRaises(PermissionError):
                    lib.configure(home,old)
            lib.configure(home,old)
            self.assertEqual(lib.require(home),old.resolve())
