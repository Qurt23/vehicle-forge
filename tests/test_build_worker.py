"""Windows integration checks for real child processes, without game assets."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest


@unittest.skipUnless(os.name == "nt", "Windows process semantics")
class WorkerTests(unittest.TestCase):
    def test_hidden_tool_streams_and_tree_cancellation(self):
        import ctypes
        # Run containment in a disposable worker, never in the test runner.
        child = """import ctypes, sys, os, time
print('window', ctypes.windll.kernel32.GetConsoleWindow())
print('stderr marker', file=sys.stderr)
print('pid', os.getpid())
time.sleep(30)
"""
        worker = f"""import project, build_events, sys
sys.path.insert(0,str(project.ROOT))
from build_worker import contain_children
contain_children()
build_events.on_stage = print
build_events.run_tool([sys.executable, '-c', {child!r}], check=True)
"""
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp)/"worker.log"
            with log.open("wb") as stream:
                proc = subprocess.Popen([sys.executable, "-c", worker],
                    cwd=Path(__file__).resolve().parent, stdout=stream, stderr=subprocess.STDOUT,
                    env=dict(os.environ, PYTHONUNBUFFERED="1"),
                    creationflags=subprocess.CREATE_NO_WINDOW)
                handle = None
                kernel = ctypes.WinDLL("kernel32", use_last_error=True)
                kernel.OpenProcess.restype = ctypes.c_void_p
                try:
                    deadline = time.monotonic() + 10
                    while proc.poll() is None and time.monotonic() < deadline:
                        if b"pid " in log.read_bytes().rstrip() and log.read_bytes().endswith(b"\n"):
                            break
                        time.sleep(.02)
                    text = log.read_text()
                    self.assertIn("window 0", text)
                    self.assertIn("stderr marker", text)
                    pid = int(text.split("pid ")[1])
                    handle = ctypes.c_void_p(kernel.OpenProcess(0x100000, False, pid))
                    self.assertTrue(handle)
                    self.assertEqual(258, kernel.WaitForSingleObject(handle, 0))
                finally:
                    proc.terminate()
                    proc.wait(5)
                    if handle:
                        result = kernel.WaitForSingleObject(handle, 5000)
                        kernel.CloseHandle(handle)
                        self.assertEqual(0, result)
