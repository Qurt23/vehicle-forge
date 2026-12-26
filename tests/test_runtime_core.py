"""Keep vehicle_runtime usable without Studio, with unchanged shared helpers."""
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import project
import project_library
from test_package_status import fixture
from vehicle_runtime import core, platform_support

ROOT = Path(__file__).resolve().parents[1]
WITHOUT_STUDIO = """
import importlib, json, pkgutil, sys
from pathlib import Path
from unittest.mock import patch
root = Path(sys.argv[1])
names = {p.stem for p in (root/"studio").glob("*.py")}

class NoStudio:
    def find_spec(self, name, path=None, target=None):
        if name in names or name in {"PySide6", "studio", "tools.runner_adapter", "tools.runner_architecture"}:
            raise ModuleNotFoundError("Studio module requested: " + name, name=name)

sys.meta_path.insert(0, NoStudio())
sys.path.insert(0, str(root))
import vehicle_runtime
# Exercise storage and original-runner VFS as first imports. They must work
# without relying on a previous project import to set up search paths.
from vehicle_runtime import package_storage, source_player
assert package_storage.location(root/"absent") == root/"absent"/"Builds"
assert source_player.workspace() == Path(sys.argv[2]).parent/"VehicleForge"
from vehicle_runtime import stock_vfs
assert stock_vfs.stream_keys(["example"], [])
for module in pkgutil.iter_modules(vehicle_runtime.__path__):
    importlib.import_module("vehicle_runtime." + module.name)

from vehicle_runtime import core, library
source = Path(sys.argv[2])
row = core.load(source/"package.json")
with patch("native_preflight.check_package"):
    library.publish("example", source)
    assert list(library.discover()) == [row]
    index = (core.HOME/"addons.tsv").read_text("utf-8")
    library.publish("example")
assert not list(library.discover())
print(json.dumps([str(core.HOME), index]))
"""


class RuntimeCore(unittest.TestCase):
    def test_runtime_installs_and_removes_without_studio(self):
        with tempfile.TemporaryDirectory() as folder:
            row = fixture(Path(folder)/"native")
            env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
            env.update(LOCALAPPDATA=folder, APPDATA=folder)
            result = subprocess.run([sys.executable, "-B", "-c", WITHOUT_STUDIO, str(ROOT),
                                     str(Path(folder)/"native")], cwd=folder, env=env, capture_output=True,
                                    text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            home, index = json.loads(result.stdout)
        self.assertEqual(Path(home), Path(folder)/"VehicleForge")
        self.assertEqual(index, f"example\t{row['modelHash']}\t{core.display_name(row['identity'])}\n")

    def test_no_delayed_studio_imports_in_runtime(self):
        names = {path.stem for path in (ROOT/"studio").glob("*.py")} | {"studio", "PySide6"}
        for path in (ROOT/"vehicle_runtime").glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
                if isinstance(node, ast.Import):
                    imports = [n.name for n in node.names]
                elif isinstance(node, ast.ImportFrom) and not node.level:
                    imports = [node.module]
                else:
                    continue
                for name in imports:
                    self.assertNotIn(name.split(".")[0], names, f"{path.name}:{node.lineno}")

    def test_streaming_and_interrupted_replacement(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder)/"receipt.json"
            reserved = target.with_suffix(".json.tmp")
            reserved.write_bytes(b"other writer")
            core.save(target, {"model": "example"})
            baseline = target.read_bytes()
            with patch.object(Path, "read_bytes", side_effect=AssertionError("whole file")):
                self.assertEqual(core.digest(target), hashlib.sha256(baseline).hexdigest())
                self.assertEqual(core.fingerprint(target), core.digest(target))
            with patch.object(Path, "replace", side_effect=OSError("interrupted")), self.assertRaises(OSError):
                core.save(target, {"model": "changed"})
            self.assertEqual(target.read_bytes(), baseline)
            self.assertEqual(reserved.read_bytes(), b"other writer")
            self.assertEqual(set(target.parent.iterdir()), {target, reserved})

    def test_studio_keeps_its_existing_names(self):
        for name in ("HOME", "load", "save", "digest", "model_hash", "display_name"):
            self.assertIs(getattr(project, name), getattr(core, name), name)
        self.assertIs(project_library.fingerprint, core.fingerprint)
        self.assertEqual(project.ROOT, core.ROOT)
        self.assertEqual(core.HOME, platform_support.local_app_data()/"VehicleForge")

    def test_file_formats_and_identities_are_unchanged(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder)/"row.json"
            core.save(file, {"name": "Kiri \u201986", "n": [1]})
            expected = '{\n  "name": "Kiri \\u201986",\n  "n": [\n    1\n  ]\n}'.replace("\n", os.linesep).encode()
            self.assertEqual(file.read_bytes(), expected)
            self.assertEqual([p.name for p in Path(folder).iterdir()], ["row.json"])
            self.assertEqual(core.digest(file), hashlib.sha256(expected).hexdigest())
            self.assertEqual(core.fingerprint(file), core.digest(file))
            file.write_bytes(b"\xef\xbb\xbf{}")
            self.assertEqual(core.load(file), {})
        self.assertEqual(core.model_hash("kiri86"), "a6cb594baee54ecc")
        self.assertEqual(core.display_name({"manufacturer": " Kiri ", "name": "86  GT"}), "Kiri 86 GT")
        self.assertEqual(core.display_name({"manufacturer": "Kiri", "name": "KIRI 86"}), "KIRI 86")
        self.assertEqual(core.display_name({"manufacturer": "", "name": "Example"}), "Example")


if __name__ == "__main__":
    unittest.main()
