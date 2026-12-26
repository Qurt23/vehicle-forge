import hashlib
import json
import os
import subprocess
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout
import io

from tools import build_preflight as preflight
import project


class NativePrerequisites(unittest.TestCase):
    def output(self, report, *, fails=False):
        result = io.StringIO()
        with redirect_stdout(result):
            if fails:
                with self.assertRaisesRegex(ValueError, "prerequisites"):
                    report.require()
            else:
                report.require()
        return result.getvalue()

    def test_missing_tools_and_unsupported_version(self):
        report = preflight.Report()
        with patch.object(preflight.shutil, "which", return_value=None):
            preflight.rust_checks(report, preflight.ROOT, "1.95")
        text = self.output(report, fails=True)
        recovery = "rustup target add" if os.name == "nt" else "system linker"
        for token in ("BLOCKED | Rust compiler", "BLOCKED | Cargo", recovery):
            self.assertIn(token, text)
        report = preflight.Report()
        with patch.object(preflight.shutil, "which", return_value="rustc.exe"), \
                patch.object(preflight, "capture", return_value="rustc 1.94.0"):
            report.check("Rust compiler", lambda: preflight.tool_version("rustc", minimum="1.95"),
                         "Install the supported Rust toolchain.")
        text = self.output(report, fails=True)
        self.assertIn("1.94.0", text)
        self.assertIn("1.95", text)
        self.assertIn("Install the supported Rust toolchain", text)

    def test_valid_tool_configuration(self):
        report = preflight.Report()
        commands = []
        def capture(args, **kwargs):
            commands.append(args)
            if "--version" in args:
                return "rustc 1.100.0" if args[0]=="rustc" else "cargo 1.100.0"
            return ""
        with patch.object(preflight.shutil, "which", side_effect=lambda name: name), \
                patch.object(preflight, "capture", side_effect=capture):
            preflight.rust_checks(report, preflight.ROOT, "1.95")
        text = self.output(report)
        self.assertIn("OK | Rust compiler", text)
        self.assertIn("OK | Cargo", text)
        if os.name == "nt":
            self.assertIn("MSVC linker / Windows SDK", text)
            self.assertTrue(any(preflight.TARGET in args for args in commands))
        else:
            self.assertIn("Rust target / linker", text)
            self.assertFalse(any("--target" in args for args in commands))

    def test_linux_encoder_only_requires_git_and_rust(self):
        from tools import setup_sources
        from vehicle_runtime import platform_support
        with patch.object(platform_support, "IS_WINDOWS", False), \
                patch.object(setup_sources, "installer") as installer, \
                patch.object(setup_sources, "encoder_ready", return_value=False), \
                patch.object(setup_sources, "build_environment") as build:
            self.assertIsNone(setup_sources.prepare_included())
            with self.assertRaisesRegex(ValueError, "docs/LINUX.md"):
                setup_sources.prepare_encoder(install=True)
            installer.assert_not_called()
            build.assert_not_called()
        with patch.object(preflight, "rust_checks") as rust, \
                patch.object(preflight, "tool_version", return_value="Git") as check, \
                patch.object(preflight.os, "name", "posix"), \
                patch.object(preflight, "python_version", return_value="3.12"):
            preflight.encoder_preflight()
        check.assert_called_once_with("git")
        rust.assert_called_once()

    def test_linux_runner_setup_stops_before_looking_for_tools_or_creating_sources(self):
        from vehicle_runtime import managed_player, player_component
        with patch("vehicle_runtime.platform_support.IS_WINDOWS", False), \
                patch("vehicle_runtime.managed_player.check_source") as check, \
                patch("vehicle_runtime.player_component.review") as review:
            for module in (managed_player, player_component):
                with self.assertRaisesRegex(ValueError, "require Windows"):
                    module.prepare(None, None, None, consent=False, progress=None, cancelled=None)
            check.assert_not_called()
            review.assert_not_called()

    def test_external_component_set_rejects_missing_and_changed_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)
            data = b"fixture"
            expected = {"plugins/menu.asi": hashlib.sha256(data).hexdigest()}
            report = preflight.Report()
            preflight.component_inputs(report, src, src, None, None, expected)
            self.assertIn("Missing menu.asi", self.output(report, fails=True))
            target = src / "plugins/menu.asi"
            target.parent.mkdir()
            target.write_bytes(b"changed")
            report = preflight.Report()
            preflight.component_inputs(report, src, src, None, None, expected)
            self.assertIn("Fingerprint mismatch", self.output(report, fails=True))
            target.write_bytes(data)
            report = preflight.Report()
            preflight.component_inputs(report, src, src, None, None, expected)
            self.assertIn("Verified", self.output(report))

    def test_missing_source_profiles_and_headers_report_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"tools").mkdir()
            (root/"tools/native-headers.json").write_text(json.dumps({
                "revision": "fixture",
                "headers": {"native.hpp": hashlib.sha256(b"header").hexdigest()},
            }))
            expected = {"profiles/title.json": hashlib.sha256(b"profile").hexdigest()}
            report = preflight.Report()
            with patch.object(preflight.shutil, "which", return_value="git"), \
                    patch.object(preflight.subprocess, "check_output",
                                 side_effect=subprocess.CalledProcessError(1, ["git"])):
                preflight.component_inputs(report, root, None, root, root, expected)
            text = self.output(report, fails=True)
            self.assertIn("Prepare-Profiles.ps1", text)
            self.assertIn("authorized VISE checkout", text)
            (root/"title.json").write_bytes(b"profile")
            report = preflight.Report()
            with patch.object(preflight.shutil, "which", return_value="git"), \
                    patch.object(preflight.subprocess, "check_output", return_value=b"header"):
                preflight.component_inputs(report, root, None, root, root, expected)
            self.assertIn("1 pinned headers verified", self.output(report))

    def test_native_build_checks_inputs_before_geometry(self):
        with patch("tools.setup_sources.encoder_ready", return_value=False), \
                patch.object(project, "environment") as env, \
                patch.object(project, "validate_with_output") as geometry:
            with self.assertRaisesRegex(ValueError, "System.*Set up vehicle compiler" if os.name == "nt" else "docs/LINUX.md"):
                project.compile_project({})
            env.assert_not_called()
            geometry.assert_not_called()
        with patch("tools.setup_sources.encoder_ready", return_value=True), \
                patch.object(project, "environment", side_effect=ValueError("Missing original data")), \
                patch.object(project, "validate_with_output") as geometry:
            with self.assertRaisesRegex(ValueError, "Missing original data.*Runner setup"):
                project.compile_project({})
            geometry.assert_not_called()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder/"vehicle-info.bin").write_bytes(b"fixture")
            paths = {"archive": str(folder/"packs.rpf"), "tools": str(folder)}
            with patch("tools.setup_sources.encoder_ready", return_value=True), \
                    patch.object(project, "environment", return_value=paths), \
                    patch("reference_data.reference", return_value=(folder/"phoenix.zft", {})) as reference, \
                    patch("reference_data.stock_index", return_value=[]) as stock:
                self.assertEqual(project.native_build_inputs(), paths)
                self.assertEqual(reference.call_count, 3)
                stock.assert_called_once_with(Path(paths["archive"]))
