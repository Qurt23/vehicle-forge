"""Run without any installed games, runners or local reference material."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import project
from glb_geometry import local_asset, safe_asset
from reference_data import validated_input
from native_preflight import verify_pose
import numpy as np

MODEL = Path(__file__).resolve().parents[1]/"tests/fixtures/panel_vehicle/panel_vehicle.glb"

class SourceTests(unittest.TestCase):
    def test_synthetic(self):
        doc, _ = project.read_geometry_source(MODEL)
        self.assertEqual(len(doc["materials"]), 6)
        self.assertEqual(len(doc["meshes"]), 23)
        self.assertEqual(set(project.detect_wheels(doc)["wheels"]), {"lf","rf","lr","rr"})

    def test_reference_vehicle_import(self):
        from fit_scene import auto_fit, inspect_scene
        example = project.ROOT / "examples/kiri86/kiri86.vehicle"
        source = example.with_suffix(".glb")
        doc, blob = project.read_geometry_source(source)
        self.assertEqual(len(doc["meshes"]), 30)
        self.assertEqual(len(doc["materials"]), 8)
        self.assertEqual(len(doc["images"]), 13)
        self.assertIn("CC-BY-4.0", doc["asset"]["extras"]["license"])
        imported = project.new(source)
        imported["config"].update(auto_fit(doc, blob, imported["config"]))
        self.assertEqual(set(imported["config"]["wheels"]), {"lf", "rf", "lr", "rr"})
        _, rows, _ = project.preflight(imported, source_only=True)
        self.assertEqual(len(rows), 8)
        saved = project.load(example)
        saved["source"] = str(source)
        self.assertEqual(len(project.validate(saved, source_only=True)), 8)
        self.assertTrue(saved["fit"]["private_handling_info"])

    def test_untrusted_path(self):
        with self.assertRaises(ValueError):
            safe_asset(MODEL.parent, "../other.bin")

    def test_local_asset_uris(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            mesh = folder / "test.gltf"
            texture_dir = folder / "textures"
            texture_dir.mkdir()
            texture = texture_dir / "paint layer.png"
            from native_materials import solid_png
            texture.write_bytes(solid_png((128, 128, 128, 255)))
            model_buffer = folder / "mesh.bin"
            model_buffer.write_bytes(b"fixture")
            mesh.write_text(
                '{"asset":{"version":"2.0"},"buffers":[{"uri":"./mesh.bin","byteLength":7}],'
                '"meshes":[],"materials":[{}],"images":[{"uri":"source/../textures/paint%20layer.png"}]}',
                encoding="utf-8")
            self.assertEqual(list(project.assets(mesh)), [mesh, texture.resolve(), model_buffer.resolve()])
            import material_sources
            output = folder / "build"
            output.mkdir()
            images = material_sources.store_materials(mesh, output)["images"]
            self.assertEqual((output / images[0]["path"]).read_bytes(), texture.read_bytes())
            with patch.object(material_sources, "MAX_TEXTURE_BYTES", 8):
                with self.assertRaisesRegex(ValueError, "Encoded texture exceeds"):
                    material_sources.store_materials(mesh, output)

            for uri in ("a/../../outside.png", "%2e%2e/outside.png",
                        "source/.%2E/textures/paint%20layer.png", "source%2f../textures/paint%20layer.png",
                        "https://example.invalid/x.png",
                        "/x.png", "x%5cpaint.png", "paint.png%3astream", "aux.png", "file.png?x"):
                with self.subTest(uri=uri), self.assertRaises(ValueError):
                    local_asset(folder, uri)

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

    def test_offline_validation_cannot_authorize_compilation(self):
        import json
        with tempfile.TemporaryDirectory() as work, patch.object(project, "HOME", Path(work)), patch.object(project, "LIB", Path(work)/"Installed"):
            data = json.loads(MODEL.with_suffix(".vehicle").read_text())
            data["source"] = str(MODEL)
            project.validate_with_output(data, source_only=True)
            with self.assertRaisesRegex(ValueError, "Local setup"):
                project.validate_with_output(data)
            stock = [project.model_hash(data["model"])] + [f"{i:016x}" for i in range(326)]
            (Path(work)/"reference-v1.json").write_text(json.dumps({"stock": stock}))
            with self.assertRaisesRegex(ValueError, "Collision"):
                project.validate_with_output(data, source_only=True)

    def test_reference_discovery_requires_both_exact_digests(self):
        import reference_data as refs
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            cat = folder/"raw"
            cat.write_bytes(bytes(581576))
            xml = folder/"nested"/"resource"
            xml.parent.mkdir()
            xml.write_bytes(bytes(1594))
            with self.assertRaisesRegex(ValueError, "component catalog"):
                refs.find_inputs(folder)
            with patch.object(refs,"CATALOG_SHA",hashlib.sha256(cat.read_bytes()).hexdigest()), patch.object(refs,"XML_SHA",hashlib.sha256(xml.read_bytes()).hexdigest()):
                self.assertEqual(refs.find_inputs(folder),(cat.resolve(),xml.resolve()))
                xml.write_bytes(b"x"*1594)
                with self.assertRaisesRegex(ValueError,"vehicle changeset"):
                    refs.find_inputs(folder)
