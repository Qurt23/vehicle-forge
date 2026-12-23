"""Build the Windows x64, image-only encoder. Never publish or refresh trust pins."""
from pathlib import Path
import hashlib
import os
import subprocess
import sys


def main():
    if len(sys.argv) != 2 or sys.platform != "win32":
        raise SystemExit("Usage on Windows x64: python tools/build_texture_encoder.py NEW_TARGET_DIR")
    source = Path(__file__).resolve().parents[1] / "compiler" / "texture_dictionary"
    target = Path(sys.argv[1]).resolve()
    if target.exists() and any(target.iterdir()):
        raise SystemExit("Select a new or empty Cargo target directory for an independent build.")
    env = os.environ.copy()
    for name in ("RUSTC", "RUSTFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER"):
        env.pop(name, None)
    flags = ["-C", "target-feature=+crt-static", "-C", "link-arg=/Brepro", "-C", "link-arg=/PDBALTPATH:%_PDB%"]
    # Windows paths may be rendered in either separator convention by a build script.
    cargo = Path(env.get("CARGO_HOME", Path.home()/".cargo")).resolve()
    for origin, label in ((Path.home(), "home"), (cargo, "cargo"), (source, "src"), (target, "out")):
        for location in dict.fromkeys((str(origin), origin.as_posix())):
            flags.append(f"--remap-path-prefix={location}=/{label}")
    env["CARGO_ENCODED_RUSTFLAGS"] = "\x1f".join(flags)
    triple = "x86_64-pc-windows-msvc"
    name = "vehicle-texture-encoder"
    for cmd in (["rustc", "-Vv"], ["cargo", "-V"],
                ["cargo", "build", "--release", "--locked", "--target", triple,
                 "--target-dir", str(target), "--bin", name]):
        subprocess.run(cmd, check=True, env=env, cwd=source)
    path = target/triple/"release"/(name + ".exe")
    data = path.read_bytes()
    for dll in (b"vcruntime140.dll", b"vcruntime140_1.dll", b"msvcp140.dll", b"api-ms-win-crt-"):
        if dll in data.lower():
            raise SystemExit("Unexpected dynamic C runtime dependency.")
    for marker in ("\\users\\", "/users/", str(source), str(target), str(cargo)):
        for codec in ("utf-8", "utf-16le"):
            if marker.lower().encode(codec) in data.lower():
                raise SystemExit("Local build path found. Do not distribute this file.")
    print(path)
    print(len(data), hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
