"""Probe the local helper without opening or reading game resources."""
import subprocess
from pathlib import Path


def capabilities(path):
    path=Path(path)
    if not path.is_file():
        return None
    try:
        result=subprocess.run([str(path),"--capabilities"],capture_output=True,timeout=10,
                              creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    except (OSError,subprocess.TimeoutExpired):
        return None
    words=result.stdout.decode("ascii",errors="replace").strip().split()
    if not result.returncode and words == ["vehicle-forge-helper-v1", "texture-encoder-v1"]:
        return {"protectedReader": False, "textureOnly": True}
    if result.returncode or words[:2]!=["vehicle-forge-helper-v1","stock-reader-v1"]:
        return None
    if len(words)!=3 or words[2] not in ("avx2=0","avx2=1"):
        return None
    return {"protectedReader":words[2]=="avx2=1"}
