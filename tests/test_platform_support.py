import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from vehicle_runtime import library, platform_support


class PlatformSupportTests(unittest.TestCase):
    def test_windows_variables_are_honoured_on_every_platform(self):
        with patch.dict(os.environ, {"LOCALAPPDATA": "/tmp/forge-local", "APPDATA": "/tmp/forge-roaming"}):
            self.assertEqual(platform_support.local_app_data(), Path("/tmp/forge-local"))
            self.assertEqual(platform_support.roaming_app_data(), Path("/tmp/forge-roaming"))

    def test_linux_defaults_use_xdg_locations(self):
        if platform_support.IS_WINDOWS:
            self.skipTest("Linux/macOS XDG defaults")
        env = {k: v for k, v in os.environ.items() if k not in ("LOCALAPPDATA", "APPDATA")}
        env["XDG_DATA_HOME"] = "/tmp/forge-xdg-data"
        env["XDG_CONFIG_HOME"] = "/tmp/forge-xdg-config"
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(platform_support.local_app_data(), Path("/tmp/forge-xdg-data"))
            self.assertEqual(platform_support.roaming_app_data(), Path("/tmp/forge-xdg-config"))
        env.pop("XDG_DATA_HOME")
        env.pop("XDG_CONFIG_HOME")
        with patch.dict(os.environ, env, clear=True), patch.object(Path, "home", return_value=Path("/home/fixture")):
            self.assertEqual(platform_support.local_app_data(), Path("/home/fixture/.local/share"))
            self.assertEqual(platform_support.roaming_app_data(), Path("/home/fixture/.config"))

    def test_tool_path_prefers_native_binary_with_exe_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            base = folder / "vehicle-texture-dictionary"
            if platform_support.IS_WINDOWS:
                self.assertEqual(platform_support.tool_path(base), base.with_name(base.name + ".exe"))
                return
            (folder / "vehicle-texture-dictionary.exe").write_bytes(b"fixture")
            self.assertEqual(platform_support.tool_path(base), base.with_name(base.name + ".exe"))
            base.write_bytes(b"fixture")
            self.assertEqual(platform_support.tool_path(base), base)
            self.assertEqual(platform_support.tool_path(base.with_name(base.name + ".exe")), base)

    def test_no_window_flags_is_safe_on_posix(self):
        self.assertIsInstance(platform_support.no_window_flags(), int)
        self.assertEqual(platform_support.binary_name("tool"), "tool" + (".exe" if platform_support.IS_WINDOWS else ""))

    @unittest.skipIf(platform_support.IS_WINDOWS, "POSIX lock semantics")
    def test_library_lock_excludes_another_process(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            script = ("import sys, time; from pathlib import Path; "
                      "from vehicle_runtime import library; "
                      f"library.HOME=Path({str(home)!r}); "
                      "ctx=library.locked(); ctx.__enter__(); print('locked', flush=True); "
                      "sys.stdin.readline()")
            env = os.environ.copy()
            child = subprocess.Popen([sys.executable, "-c", script], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, text=True, env=env)
            try:
                self.assertEqual(child.stdout.readline().strip(), "locked")
                with patch.object(library, "HOME", home):
                    with self.assertRaises(OSError):
                        with library.locked():
                            pass
            finally:
                if child.poll() is None:
                    child.stdin.write("\n")
                    child.stdin.flush()
                child.wait(timeout=10)
            with patch.object(library, "HOME", home):
                with library.locked():
                    pass


if __name__ == "__main__":
    unittest.main()
