import hashlib
import io
import json
import subprocess
import zipfile
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from vehicle_runtime.runner_dependencies import MANIFEST, runtime_errors, recovery_message


class RunnerDependencies(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("vehicle_runtime.platform_support.IS_WINDOWS", True))
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.source = self.root / "source"
        self.exe = self.root / "target/release/vodka.exe"
        self.exe.parent.mkdir(parents=True)
        self.exe.write_bytes(b"fixture")
        self.destination = self.root / "evaluation-pair"
        self.destination.mkdir()
        self.revision = "fixture"
        self.shaders = {
            "test.compute.dxil": b"DXBC synthetic",
            "test.compute.views": b"binding metadata",
            "nvidia-od/test.compute.dxil": b"DXBC alternate",
        }
        self.agility = {"D3D12Core.dll": b"fixture runtime", "LICENSE.txt": b"fixture license"}
        self.spec = {
            "shaderFiles": list(self.shaders),
            "agilityFiles": {name: hashlib.sha256(data).hexdigest()
                             for name, data in self.agility.items()},
            "agilityPackage": "fixture",
        }
        for name, data in self.shaders.items():
            path = self.source / "target/shader-replace" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            if not name.endswith(".dxil"):
                path = self.source / "shaders/replace" / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        self.runtime_source = self.root / "publisher"
        for name, data in self.agility.items():
            path = self.runtime_source / "D3D12" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    def test_external_runtime_is_checked_without_writing(self):
        import shutil
        errors = runtime_errors(self.destination, self.spec, self.revision)
        self.assertEqual(len(errors), 5)
        self.assertIn("Select a complete installation", recovery_message(errors, self.spec))
        self.assertFalse(list(self.destination.iterdir()))
        shutil.copytree(self.runtime_source, self.destination, dirs_exist_ok=True)
        shutil.copytree(self.source/"target/shader-replace", self.destination/"shader-replace")
        manifest = self.destination/MANIFEST
        manifest.write_text(json.dumps(dict(schema=1, revision=self.revision, agilityPackage="fixture",
            shaderSha256={k:hashlib.sha256(v).hexdigest() for k,v in self.shaders.items()})))
        self.assertFalse(runtime_errors(self.destination, self.spec, self.revision))
        with patch("urllib.request.urlopen") as network, patch("subprocess.run") as process:
            for name in ("D3D12/D3D12Core.dll","shader-replace/test.compute.views",
                         "shader-replace/test.compute.dxil", MANIFEST):
                path = self.destination/name
                old = path.read_bytes()
                for bad in (b"", b"DXBC changed"):
                    path.write_bytes(bad)
                    self.assertTrue(runtime_errors(self.destination, self.spec, self.revision))
                    self.assertEqual(path.read_bytes(), bad)
                path.unlink()
                if name != MANIFEST:
                    self.assertIn(name,runtime_errors(self.destination,self.spec,self.revision))
                path.write_bytes(old)
            self.assertFalse(runtime_errors(self.destination, self.spec, self.revision))
            network.assert_not_called()
            process.assert_not_called()
