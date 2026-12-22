import hashlib
import io
import json
import subprocess
import zipfile
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import build_runner
from tools.runner_dependencies import stage_runtime
from vehicle_runtime.runner_dependencies import MANIFEST, runtime_errors, recovery_message


class RunnerDependencies(unittest.TestCase):
    def setUp(self):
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

    def stage(self, **kwargs):
        with patch("tools.runner_dependencies.selected_spec", return_value=self.spec):
            stage_runtime(self.destination, self.source, self.exe, "vodka-072",
                          self.revision, **kwargs)

    def test_missing_and_successful_repeated_staging(self):
        errors = runtime_errors(self.destination, self.spec, self.revision)
        self.assertEqual(len(errors), 5)
        self.assertIn("--repair-runtime", recovery_message(errors, self.spec))
        marker = self.destination / "save.dat"
        marker.write_bytes(b"preserve")
        with patch("tools.runner_dependencies.subprocess.run") as download:
            self.stage(runtime_source=self.runtime_source)
            download.assert_not_called()
            self.assertFalse(runtime_errors(self.destination, self.spec, self.revision))
            shader = self.destination / "shader-replace/test.compute.dxil"
            mtime = shader.stat().st_mtime_ns
            (self.destination / "shader-replace/test.compute.views").unlink()
            self.assertIn("shader-replace/test.compute.views",
                          runtime_errors(self.destination, self.spec, self.revision))
            self.stage(runtime_source=self.runtime_source)
            download.assert_not_called()
            self.assertEqual(shader.stat().st_mtime_ns, mtime)
            self.assertEqual(marker.read_bytes(), b"preserve")
            self.assertFalse(runtime_errors(self.destination, self.spec, self.revision))
        manifest = self.destination / MANIFEST
        original_manifest = manifest.read_bytes()
        manifest.write_text('{}', encoding="utf-8")
        self.assertIn(MANIFEST, runtime_errors(self.destination, self.spec, self.revision))
        manifest.write_bytes(original_manifest)
        shader.write_bytes(b"DXBC modified")
        self.assertIn("shader-replace/test.compute.dxil (hash mismatch)",
                      runtime_errors(self.destination, self.spec, self.revision))
        with self.assertRaisesRegex(ValueError, "Conflicting runner dependency"):
            self.stage(runtime_source=self.runtime_source)
        self.assertEqual(shader.read_bytes(), b"DXBC modified")

    def test_missing_build_shader_fails_before_download_or_publication(self):
        (self.source / "target/shader-replace/test.compute.views").unlink()
        with patch("tools.runner_dependencies.subprocess.run") as download:
            with self.assertRaisesRegex(ValueError, "Cargo shader-replace"):
                self.stage(runtime_source=self.runtime_source)
            download.assert_not_called()
        self.assertFalse(list(self.destination.iterdir()))

    def package(self, *, bad_file=False, bad_archive=False):
        content = io.BytesIO()
        with zipfile.ZipFile(content, "w") as archive:
            for name, data in self.agility.items():
                member = "build/native/bin/x64/" + name if name.endswith(".dll") else name
                archive.writestr(member, b"wrong" if bad_file else data)
            archive.writestr("not-needed.dll", b"unrelated")
        checksum = hashlib.sha256(content.getvalue()).hexdigest()
        pins = patch.dict("tools.runner_dependencies.AGILITY_ARCHIVES",
                          {"fixture": "wrong" if bad_archive else checksum})
        pins.start()
        self.addCleanup(pins.stop)
        content.seek(0)
        return content

    def test_downloader_uses_selected_upstream_component(self):
        def signature(cmd, **kwargs):
            self.assertNotIn("-File", cmd)
            self.assertNotIn("-ExecutionPolicy", cmd)
            self.assertIn("Get-AuthenticodeSignature", cmd[-1])
            self.assertIn("Microsoft Corporation", cmd[-1])
            self.assertTrue(kwargs["check"])
            self.assertEqual(set(p.name for p in kwargs["cwd"].iterdir()), set(self.agility))
        with (patch("urllib.request.urlopen", return_value=self.package()) as get,
              patch("tools.runner_dependencies.subprocess.run", side_effect=signature) as call):
            self.stage()
            self.assertFalse(runtime_errors(self.destination, self.spec, self.revision))
            self.assertTrue((self.destination / MANIFEST).is_file())
            self.stage()
            self.assertEqual(call.call_count, 1)
            self.assertEqual(get.call_count, 1)
            self.assertIn("/microsoft.direct3d.d3d12/fixture/", get.call_args.args[0])

    def test_invalid_archive_or_signer_is_not_staged(self):
        with patch("urllib.request.urlopen", return_value=self.package(bad_archive=True)):
            with self.assertRaisesRegex(ValueError, "Unverified Microsoft Agility package"):
                self.stage()
        self.assertFalse(list(self.destination.iterdir()))
        with (patch("urllib.request.urlopen", return_value=self.package()),
              patch("tools.runner_dependencies.subprocess.run",
                    side_effect=subprocess.CalledProcessError(1, ["signature"]))):
            with self.assertRaises(subprocess.CalledProcessError):
                self.stage()
        self.assertFalse(list(self.destination.iterdir()))

    def test_both_pair_destinations_include_runtime_outputs(self):
        self.destination.rmdir()
        components = self.root / "components"
        components.mkdir()
        (components / "core.dll").write_bytes(b"fixture component")
        host = hashlib.sha256(self.exe.read_bytes()).hexdigest()
        expected = {"core.dll": hashlib.sha256(b"fixture component").hexdigest()}
        policy = self.root / "approval.json"
        with (
            patch("tools.runner_dependencies.selected_spec", return_value=self.spec),
            patch.object(build_runner, "RUNNER_PROFILES",
                         {"vodka-072": (self.revision, "vodka", "fixture")}),
            patch.object(build_runner, "VODKA_NATIVE_PAIR", expected),
            patch.object(build_runner, "approval_path", return_value=policy),
        ):
            with patch.object(build_runner, "VODKA_NATIVE_HOST", host):
                build_runner.pairing(self.root, self.exe, components, "vodka-072",
                                     self.revision, runtime_source=self.runtime_source)
            with (
                patch.object(build_runner, "VODKA_NATIVE_HOST", "different"),
                patch("sys.stdin.isatty", return_value=False),
                patch("builtins.input", return_value="declined"),
            ):
                with self.assertRaisesRegex(ValueError,"interactive terminal"):
                    build_runner.pairing(self.root,self.exe,components,"vodka-072",self.revision,evaluate=True,
                                         runtime_source=self.runtime_source)
                with self.assertRaisesRegex(ValueError,"was not approved"):
                    build_runner.pairing(self.root,self.exe,components,"vodka-072",self.revision,evaluate=True,
                                         runtime_source=self.runtime_source,approval_stdin=True)
                self.assertFalse((self.root/"evaluation-pair").exists())
            with (
                patch.object(build_runner, "VODKA_NATIVE_HOST", "different"),
                patch("sys.stdin.isatty", return_value=False),
                patch("builtins.input", return_value=host),
            ):
                build_runner.pairing(self.root, self.exe, components, "vodka-072",
                                     self.revision, evaluate=True,
                                     runtime_source=self.runtime_source,approval_stdin=True)
        for folder in ("verified-pair", "evaluation-pair"):
            pair = self.root / folder
            self.assertEqual((pair / self.exe.name).read_bytes(), self.exe.read_bytes())
            self.assertFalse(runtime_errors(pair, self.spec, self.revision))
        self.assertTrue(policy.is_file())

    def test_interrupted_staging_requires_exact_report_files_and_new_consent(self):
        self.destination.rmdir()
        exe = self.root / "target" / build_runner.TARGET / "release" / self.exe.name
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b"fixture VEHICLE_FORGE_STARTUP_ARCHIVE_OVERLAY_V1 active")
        components = self.root / "components"
        components.mkdir()
        plugin = components / "fixture.dll"
        plugin.write_bytes(b"tested")
        source_lock = self.source / "Cargo.lock"
        source_lock.write_bytes(b"locked")
        expected = {plugin.name: build_runner.digest(plugin)}
        runner = "vodka-081-test"
        report = self.root / "pairing-report.json"
        policy = self.root / "approval.json"
        provenance = dict(startupArchiveOverlay=1, target=build_runner.TARGET,
                          profile="release", componentTests="tested", viseForgeBuiltRevision="vise",
                          cargoLockSha256=build_runner.digest(source_lock),
                          patchSha256=build_runner.digest(build_runner.PATCH),
                          overlayPatchSha256=build_runner.digest(build_runner.OVERLAY_PATCH))
        with (patch.dict(build_runner.RUNNER_PROFILES, {runner:(self.revision,"vodka","fixture")}),
              patch.object(build_runner, "VODKA_NATIVE_PAIR", expected),
              patch.object(build_runner, "approval_path", return_value=policy),
              patch.object(build_runner, "version", side_effect=lambda *a, **k: self.revision if k else "vise"),
              patch.object(build_runner, "managed_environment", return_value={}),
              patch.object(build_runner, "verify_bridge"),
              patch.object(build_runner, "stage_runtime") as stage,
              patch("builtins.input", return_value="no") as consent,
              patch("builtins.print")):
            with self.assertRaisesRegex(ValueError, "was not approved"):
                build_runner.pairing(self.root, exe, components, runner, self.revision, provenance,
                                     True, approval_stdin=True)
            fingerprint, data = build_runner.pending_stage(self.root, runner)
            original = report.read_bytes()
            self.assertEqual(data, json.loads(original))

            def retry():
                build_runner.resume_staging(self.root, runner, fingerprint, self.source, self.source, True)

            consent.reset_mock()
            report.write_bytes(original + b" ")
            with self.assertRaisesRegex(ValueError, "no longer available"):
                retry()
            report.write_bytes(original)
            plugin.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "previous build changed"):
                retry()
            consent.assert_not_called()
            self.assertEqual(report.read_bytes(), original)
            plugin.write_bytes(b"tested")
            with self.assertRaisesRegex(ValueError, "was not approved"):
                retry()
            stage.assert_not_called()
            self.assertFalse(policy.exists())
            consent.return_value = build_runner.digest(exe)
            retry()
            self.assertEqual(consent.call_count, 2)
            self.assertTrue(policy.is_file())
            stage.assert_called_once()
            self.assertIsNone(build_runner.pending_stage(self.root, runner))

    def test_bad_publisher_hash_is_not_staged(self):
        with patch("urllib.request.urlopen", return_value=self.package(bad_file=True)):
            with self.assertRaisesRegex(ValueError, "Unverified Agility SDK"):
                self.stage()
        self.assertFalse(list(self.destination.iterdir()))
