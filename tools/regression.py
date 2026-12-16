"""Run regression tests with synthetic resources and fresh user state."""
from pathlib import Path
import os, subprocess, sys, tempfile

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as session:
    env = dict(os.environ, LOCALAPPDATA=session, APPDATA=session,
               PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
               PYTHONPATH=os.pathsep.join(str(root/p) for p in (".","compiler","research","studio")))
    subprocess.run([sys.executable, "tests/generate.py"], cwd=root, env=env, check=True)
    for folder in ("studio","tests"):
        subprocess.run([sys.executable,"-m","unittest","discover","-s",folder,"-v"],
                       cwd=root, env=env, check=True)
