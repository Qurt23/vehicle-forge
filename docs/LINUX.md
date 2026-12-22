# Linux development environment

Vehicle Forge Studio and the offline tooling can run on Linux. This covers editing, project
libraries, workspace storage, reference readers, compiler preparation and regression tests.
The native VISE runner build, runner setup/pairing, compact game environment, game launch and
in-game verification still require Windows: those code paths use Windows handles, processes,
the MSVC/Windows SDK toolchain and the Windows game executable. On Linux they report as
unavailable instead of calling missing Windows APIs.

## Requirements

- Python 3.12–3.15 with `venv`
- The pinned Python packages from `studio/requirements.txt`, excluding the Windows-only PyInstaller
  packaging entries (the runtime packages work on Linux)
- Rust/Cargo for the texture-dictionary encoder (`tools/vehicle-texture-dictionary`)
- On headless/GPU-less machines: Mesa software rendering (`libgl1-mesa-dri`, `libegl-mesa0`) and
  either `QT_QPA_PLATFORM=offscreen` or Xvfb (`xvfb-run -a`); set `LIBGL_ALWAYS_SOFTWARE=1` and
  `QT_OPENGL=software` if the offscreen platform cannot create an OpenGL context

Studio stores its data under the XDG locations by default:

- data/workspace selector: `~/.local/share/VehicleForge`
- config: `~/.config/VehicleForge`

`LOCALAPPDATA` and `APPDATA` are still honored when set (used by the Windows builds and tests).

## Run from source

```sh
python3 -m venv .venv
.venv/bin/pip install PySide6-Essentials==6.12.1 shiboken6==6.12.1 numpy==2.5.5 pillow==13.0.0 \
  PyOpenGL==4.0.0 mmh3==5.3.2 zstandard==0.26.0 zopfli==0.4.3 packaging==26.4 pefile==2024.8.26
.venv/bin/python studio/main.py
```

Build the Rust encoder with Cargo and place the binary in `tools/` (or use the platform-aware
build path in `tools/setup_sources.py`):

```sh
cargo build --locked --release --manifest-path compiler/texture_dictionary/Cargo.toml \
  --bin vehicle-texture-dictionary
cp compiler/texture_dictionary/target/release/vehicle-texture-dictionary tools/
```

On Linux the encoder binary is named `tools/vehicle-texture-dictionary`; on Windows
`tools/vehicle-texture-dictionary.exe` still applies.

## Verify

```sh
# on a headless machine with no display:
QT_OPENGL=software LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a .venv/bin/python tools/regression.py
# headless CI with Mesa software OpenGL:
QT_OPENGL=software LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a .venv/bin/python studio/main.py --verify-offline
```

The regression suite skips tests that need Windows-only facilities (symlink/reparse behavior,
`shared_file_handles`, PowerShell discovery and Windows job objects). Everything else runs on
Linux.

## What is not supported on Linux yet

- `tools/build_runner.py` native runner builds, VISE/ASI runtime loading, runner setup and pairing
- `shared_game.py` compact environments and inherited shared file handles
- Launching the Windows game and testing mods in-game
- The PowerShell source launcher (`tools/Start-Studio.ps1`); use the commands above instead
