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
        for folder in ("tools","studio","empty","vehicle_runtime","compiler/texture_dictionary"):
            (root/folder).mkdir(parents=True)
        for name in ("Start-Studio.ps1","check_studio_env.py","encoder_release.py"):
            shutil.copyfile(source/"tools"/name,root/"tools"/name)
        lock = root/"studio"/f"windows-runtime-py3{sys.version_info.minor}.lock"
        original = (source/"studio"/lock.name).read_bytes()
        lock.write_bytes(original)
        (root/"studio/main.py").write_text("import sys\nassert sys.argv[1:] == ['--verify-offline']\n")
        # The developer launcher now delegates preflight to prepare_encoder.
        # Exercise that implementation but never inspect or install a real toolchain.
        for name in ("vehicle_runtime/platform_support.py", "vehicle_runtime/helper_status.py",
                     "compiler/texture_dictionary/Cargo.toml"):
            shutil.copyfile(source/name, root/name)
        shutil.copyfile(source/"tools/setup_sources.py", root/"tools/encoder_fixture.py")
        (root/"tools/setup_sources.py").write_text(r"""
from unittest.mock import patch
from tools import encoder_fixture as encoder

def prepare_encoder(*, progress, install=False):
    assert not install
    with patch.object(encoder, "cache", return_value=encoder.ROOT), \
         patch.object(encoder, "encoder_ready", return_value=False), \
         patch.object(encoder, "encoder_path", return_value=encoder.ROOT/"unused.exe"), \
         patch.object(encoder, "select_rust"), \
         patch.object(encoder, "setup_msvc", side_effect=AssertionError):
        return encoder.prepare_encoder(progress=progress)
""")
        (root/"tools/build_preflight.py").write_text(
            "import sys\nassert sys.argv[1:] == ['encoder']\nsys.exit('synthetic preflight denied')\n")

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
        refused = launch("-BuildEncoder",fail=True)
        assert b"synthetic preflight denied" in refused and b"Compiler setup failed" in refused, refused
        assert pointer.read_text() == prior and not (root/"unused.exe").exists()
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
