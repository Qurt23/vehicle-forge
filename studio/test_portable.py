import hashlib
import io
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import portable_reader as reader
from tools import build_portable as bundle, setup_sources
from vehicle_runtime import portable as kit


class PortableDistribution(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve()

    def test_collection_contains_runtime_not_local_artifacts(self):
        for name in ("studio/main.py", "compiler/reference_data.py", "vehicle_runtime/portable.py",
                     "studio/portable_reader.py", "examples/kiri86/kiri86.glb"):
            self.assertTrue(bundle.source_file(name), name)
        for name in ("tools/gta5/bin/Release/net8.0/Read.dll", "tools/build_runner.py",
                     "studio/test_release.py", "tools/gta5/Program.cs", "studio/runner.json",
                     "vehicle_runtime/pairing-report.json", "build/vehicle_runtime.asi", "research/historical/a.py"):
            self.assertFalse(bundle.source_file(name), name)
        self.assertTrue(bundle.wheel_file("PySide6/Qt6OpenGLWidgets.dll"))
        self.assertTrue(bundle.wheel_file("PySide6/plugins/platforms/qwindows.dll"))
        self.assertFalse(bundle.wheel_file("PySide6/Qt6Qml.dll"))
        self.assertFalse(bundle.wheel_file("PySide6/designer.exe"))

    def test_no_traversal_or_overwrite(self):
        for name in ("../escape", "/abs", "C:/bad", "a\\b"):
            with self.subTest(name=name), ZipFile(io.BytesIO(), "w") as archive:
                archive.writestr(name, "bad")
                with self.assertRaises(ValueError):
                    bundle.extract(archive, self.root, lambda n: True)

    def test_missing_portable_helper_never_starts_build(self):
        with patch.object(kit, "PORTABLE", True), patch.object(setup_sources, "encoder_ready", return_value=False), \
                patch.object(setup_sources, "build_environment", side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, "complete"):
                setup_sources.prepare_encoder()

    def test_reader_requires_exact_approved_inventory(self):
        pins = {}
        for name in reader.READER_FILES:
            (self.root / name).write_bytes(b"sample")
            pins[name] = hashlib.sha256(b"sample").hexdigest()
        self.assertTrue(reader.reader_ready(self.root, pins))
        (self.root / "unsigned.dll").write_bytes(b"extra")
        with self.assertRaises(ValueError):
            reader.reader_ready(self.root, pins)
        with self.assertRaises(ValueError):
            reader.reader_path({"Read.dll": "partial"})

    def test_reader_runtime_corruption_stops_before_extraction(self):
        path = self.root / "bad.zip"
        path.write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError, "Unexpected Microsoft"):
            reader.unpack_runtime(path, self.root / "runtime", {})
        self.assertFalse((self.root / "runtime").exists())

    def test_system_runtime_detection_needs_core_and_hostfxr(self):
        folder = self.root / "dotnet"
        folder.mkdir()
        (folder / "dotnet.exe").write_bytes(b"host")
        with patch.dict("os.environ", {"ProgramW6432": str(self.root)}), patch.object(reader, "base", return_value=self.root):
            self.assertIsNone(reader.find_runtime())
            for name in ("host/fxr/8.0.10/hostfxr.dll", "shared/Microsoft.NETCore.App/8.0.10/coreclr.dll"):
                path = folder / name
                path.parent.mkdir(parents=True)
                path.write_bytes(b"runtime")
            self.assertEqual(reader.find_runtime(), folder / "dotnet.exe")

    def test_runner_consent_bound_to_release_and_all_bytes(self):
        key = "vodka-0.8.1"
        revision, binary, _ = kit.RUNNER_PROFILES[key]
        source = self.root / "input"
        target = self.root / "application"
        policy = self.root / "decisions" / "approved.json"
        files = set(kit.COMPONENTS) | {binary + ".exe", "runner-runtime.json"}
        for n in files:
            path = source / n
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"fixture")
        (source / "foreign.dll").write_bytes(b"never copied")
        pack = dict(files=kit.inventory(source, files), revision=revision, overlay=False)
        accepted = kit.pack_id(pack)
        with patch.object(kit, "runner_files", return_value=files), patch.object(kit, "reviewed_profiles", return_value=True), \
                patch.object(kit, "runtime_errors", return_value=[]), patch.object(kit, "approval_path", return_value=policy):
            with self.assertRaisesRegex(ValueError, "Review"):
                kit.install_pack(key, pack, source, target, "")
            with self.assertRaisesRegex(ValueError, "match"):
                kit.install_pack(key, pack, source, target, accepted, True)
            (source / "vise_core.dll").write_bytes(b"different")
            with self.assertRaisesRegex(ValueError, "changed"):
                kit.install_pack(key, pack, source, target, accepted)
            self.assertFalse(policy.exists())
            (source / "vise_core.dll").write_bytes(b"fixture")
            exe = kit.install_pack(key, pack, source, target, accepted)
            self.assertTrue(policy.exists())
            self.assertTrue(exe.exists())
            self.assertFalse((exe.parent / "foreign.dll").exists())
            with patch.object(kit, "approval", return_value=None):
                with self.assertRaisesRegex(ValueError, "removed"):
                    kit.install_pack(key, pack, source, target, accepted)

    def test_runtime_manifest_cannot_add_an_executable(self):
        key = "vodka-0.8.1"
        pins = dict.fromkeys(kit.runner_files(key), "0" * 64)
        pins["extra.dll"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "match"):
            kit.check_pack(key, dict(files=pins, revision=kit.RUNNER_PROFILES[key][0], overlay=False))
