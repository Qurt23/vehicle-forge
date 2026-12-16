"""Run without any installed games, runners or local reference material."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import project
from glb_geometry import safe_asset
from reference_data import validated_input
from native_preflight import verify_pose
import numpy as np

MODEL = Path(__file__).resolve().parents[1]/"examples/kestrel/kestrel.glb"

class SourceTests(unittest.TestCase):
    def test_synthetic(self):
        doc, _ = project.read_geometry_source(MODEL)
        self.assertEqual(len(doc["materials"]), 6)
        self.assertEqual(len(doc["meshes"]), 23)
        self.assertEqual(set(project.detect_wheels(doc)["wheels"]), {"lf","rf","lr","rr"})

    def test_untrusted_path(self):
        with self.assertRaises(ValueError):
            safe_asset(MODEL.parent, "../other.bin")

    def test_digest(self):
        digest=hashlib.sha256(MODEL.read_bytes()).hexdigest()
        self.assertEqual(validated_input(MODEL,digest,"test"),MODEL.read_bytes())
        with self.assertRaises(ValueError):
            validated_input(MODEL,"0"*64,"test")

    def test_pose(self):
        pose=np.eye(4)[None,:,:3]
        verify_pose([65535],pose,pose)
        with self.assertRaises(ValueError):
            verify_pose([65535],pose,np.zeros_like(pose))

    def test_bad_package_cleanup(self):
        from zipfile import ZipFile
        with tempfile.TemporaryDirectory() as tmp, patch.object(project,"HOME",Path(tmp)):
            parent=Path(tmp)/"Projects"
            parent.mkdir()
            zip_path=Path(tmp)/"bad.vadd"
            with ZipFile(zip_path,"w") as archive:
                archive.writestr("vehicle.json",'{"source":"../test.glb"}')
            with self.assertRaises(ValueError):
                project.unpack(zip_path)
            self.assertFalse(list(parent.iterdir()))
    def test_per_section_masks(self):
        from native_palette import section_masks, validate_section_masks
        joints=[0,37,294,37]
        valid=section_masks(joints,295,0x30)
        self.assertEqual(len(valid),4*144)
        validate_section_masks(valid,joints,295,0x30)
        for data in (bytes(40),valid[:-1],bytes(len(valid)),valid[144:]+valid[:144]):
            with self.assertRaises(ValueError):
                validate_section_masks(data,joints,295,0x30)
        with self.assertRaises(ValueError):
            section_masks([295],295,0x30)
    def test_isolated_archive_ownership(self):
        from vehicle_runtime import runners
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            archive=root/"packs.rpf"
            archive.write_bytes(b"synthetic")
            with patch.object(runners,"HOME",root):
                self.assertFalse(runners.archive_in_use(archive,"new"))
                project.save(root/"multi-host.json",{"privateArchive":str(archive)})
                self.assertTrue(runners.archive_in_use(archive,"new"))
                self.assertFalse(runners.archive_in_use(archive,runners.REFERENCE))
