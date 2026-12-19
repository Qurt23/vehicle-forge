"""Exercise the launcher against disposable files only. Requires official wheel access."""
from pathlib import Path
import tempfile
import shutil
import subprocess
import sys


def run():
    source = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        for folder in ("tools","studio","empty"):
            (root/folder).mkdir()
        for name in ("Start-Studio.ps1","check_studio_env.py"):
            shutil.copyfile(source/"tools"/name,root/"tools"/name)
        lock = root/"studio"/f"windows-runtime-py3{sys.version_info.minor}.lock"
        original = (source/"studio"/lock.name).read_bytes()
        lock.write_bytes(original)
        (root/"studio/main.py").write_text("import sys\nassert sys.argv[1:] == ['--verify-offline']\n")
        (root/"tools/build_preflight.py").write_text("import sys\nassert sys.argv[1:] == ['encoder']\nsys.exit(1)\n")

        def launch(*args, fail=False):
            result = subprocess.run(["powershell.exe","-NoProfile","-File","tools/Start-Studio.ps1",
                                     "-VerifyOffline","-Python",sys.executable,*args],
                                    cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            if bool(result.returncode)!=fail:
                raise RuntimeError(result.stdout.decode(errors="replace"))
            return result.stdout

        launch()
        pointer = root/"build/studio-envs/current"
        prior = pointer.read_text()
        assert b"Reusing healthy" in launch("-WheelDirectory","empty")
        assert b"Native encoder prerequisites failed" in launch("-BuildEncoder",fail=True)
        lock.write_bytes(original+b"\n# simulated update\n")
        assert b"Dependency check failed" in launch("-WheelDirectory","empty",fail=True)
        assert pointer.read_text()==prior
        lock.write_bytes(original)
        assert b"Reusing healthy" in launch("-WheelDirectory","empty")
        marker = pointer.parent/prior/"verified.lock"
        marker.write_text("invalid")
        launch()
        assert pointer.read_text()!=prior and marker.is_file()
        print("Fresh, reuse, failed upgrade, recovery and replacement passed.")


if __name__=="__main__":
    run()
