# Windows build

Use Python 3.12 x64, MSVC with the C++ workload, CMake, Git and Rust with Cargo. Start at the repository root in PowerShell.

~~~powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r studio/requirements.txt
.venv/Scripts/python tools/regression.py
.venv/Scripts/python studio/main.py
./tools/Start-Studio.ps1 -BuildEncoder -Python .venv/Scripts/python.exe
~~~

Close the editor before rebuilding. The final command compiles the encoder with the Cargo lockfile, copies it to tools and opens Studio. Dependency resolution may require network access. The Developer Preview is source only. Keep the local build output on your machine.

For the native runtime, place the companion repository in a sibling folder named vise-forge. Use a developer shell.

~~~powershell
cmake -S . -B build/runtime -A x64 -DVISE_INCLUDE_DIR=../vise-forge/sdk/include
cmake --build build/runtime --config Release
ctest --test-dir build/runtime -C Release --output-on-failure
~~~

Check the CMake output for the vehicle_runtime target. Absence of the include directory disables that target. See [local setup](GETTING_STARTED.md).

## Local test pair

The component digests in vehicle_runtime/compatibility.py describe one local Windows Release build of Vise Forge f1256d0 (production binaries built before the documentation-only change) and the companion runtime. They identify binaries for acceptance testing. They do not certify gameplay. A different build must be reviewed and paired as a complete set. Never disable digest checks. Keep runner binaries and native profile files outside Git.

For a reproducible local pairing review, build both source checkouts in Release x64 with the same MSVC toolset. Import the verified Vise Forge headers and profiles through its preparation tools. Run both CTest suites and the cross-project plugin ABI smoke described in the Vise Forge build guide. Record the source commits, toolset version, test results and Get-FileHash SHA-256 for each of the five binaries and two profile JSON files. When comparing an already reviewed set, use dumpbin /HEADERS, /IMPORTS and /EXPORTS to localize differences and check section contents. Ignore only explained PE build metadata during comparison. The actual component check always uses full, unmodified file hashes. An ABI smoke result does not approve the host or enable production fingerprints.

For deployment, arrange a verified local component set in a folder with vise_core.dll and xinput1_4.dll at its root, the two JSONs under profiles, and vise-menu.asi, vise-vfs.asi and vehicle_runtime.asi under plugins. Use **Runner profiles → Install / repair Vise Forge** and select that folder. The selected files must match the pinned set and the runner executable must match a supported fingerprint. No reference installation is needed for this operation. Rebuilds with different hashes remain under review until validated with the matching adapter-enabled host.

## Regression suite

Run python tools/regression.py from the repository root with the documented dependencies. The command regenerates the rigid test mesh, runs the Studio security tests and the compiler and editor regressions in temporary application directories. On Windows the only optional case needs FORGE_TEST_DATA_ARCHIVE set to a locally authorized matching data.rpf. Without it the test reports a skip. Do not put that file in the checkout or CI. These tests do not start a game.

See [Game Data & Resources](RESOURCES.md) for per-user storage and validated deployment. Keep all private inputs and generated profile files outside Git.

## Reproduce the pinned Windows environment

Use a new CPython 3.12 x64 environment. The platform-specific lock covers direct and transitive wheels. Keep any wheel cache outside the checkout.

~~~powershell
python -m venv .venv
.venv/Scripts/python -m pip install --only-binary=:all: --require-hashes -r studio/windows-py312.lock
.venv/Scripts/python -m pip check
.venv/Scripts/python tools/regression.py
./tools/Start-Studio.ps1 -BuildEncoder -Python .venv/Scripts/python.exe
~~~

The encoder uses the pinned OpenRage revision. The paired runtime build requires the external native headers in the Vise Forge source checkout. Set VISE_INCLUDE_DIR to the actual local sdk/include directory. Ordinary pull requests use only this repository. No workflow deploys a plugin or runs a game.

## Build a local ABI-1 reference runner

Use Python 3.12, Git, Rust with the `x86_64-pc-windows-msvc` target, and
Visual Studio C++ Build Tools with the Windows SDK. Check out the exact
upstream commit and prepare the local Vise Forge and Vehicle Forge Runtime
components using the build steps above.

| Script selector | Upstream | Commit |
|---|---|---|
| `larp-city` | [LARP City](https://github.com/larpcity/larp) | `cb5d7f63daea6511946979887c7ffceb70fa6669` |
| `vodka-072` | [Vodka](https://git.gtahub.st/skuza/vodka) | `eeb86aeed707beb080e1be68b2aec411ac8d9cbd` |

From the Vehicle Forge checkout, run this with paths to your local checkouts,
component folder, and a new build directory outside those trees.

```powershell
python tools/build_runner.py vodka-072 --upstream C:\Forge\vodka-src --vise C:\Forge\vise-forge --components C:\Forge\local-components --output C:\Forge\vodka-abi1-build
```

The script uses a separate clone at the verified commit, checks and applies
the matching patch, and runs a locked Cargo Release build. The patch sources
under `tools/runner-patches/` are separate GPL-3.0-or-later runner patches.
The bundled startup dispatcher remains in Vise Forge.

The component folder uses the deployment layout above. After building, the
script writes `pairing-report.json` with the full observed SHA-256 values.
Only a match against the existing host-specific pins produces `verified-pair`.
A different compiler or build path can change binary fingerprints. Keep such
a build local and submit the exact host and component hashes for review with
the corresponding build and native test evidence. The report is diagnostic
data and cannot authorize a build. The staged files still require an isolated
runner setup with authorized title inputs and the normal runtime checks.

## Developer Preview source launcher

Install [official CPython 3.12 x64](https://www.python.org/downloads/windows/). If python resolves to a different version, pass its full path with -Python. Use the [official Microsoft x64 runtime](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist) if Windows lacks the runtime DLLs. You can use the offline editor with Python and the runtime wheels.

~~~powershell
./tools/Start-Studio.ps1 -VerifyOffline
./tools/Start-Studio.ps1
~~~

The locked wheels, including [PySide6 Essentials](https://pypi.org/project/PySide6-Essentials/6.12.1/) and [Shiboken6](https://pypi.org/project/shiboken6/6.12.1/), are installed directly from PyPI. For a disconnected machine use -WheelDirectory with wheels previously downloaded using the runtime lock. Keep the venv and wheel cache out of source archives. See the [Qt binding license information](https://doc.qt.io/qtforpython-6/licenses.html) for the separately installed packages. A standalone DLL bundle is a separate build output.

For native resource compilation, install [Rust](https://rustup.rs/) and the [Visual Studio C++ Build Tools](https://visualstudio.microsoft.com/downloads/), then run ./tools/Start-Studio.ps1 -BuildEncoder once. It builds the existing locked encoder locally. Use Game Data & Resources afterward for the authorized original resources. The launcher starts Studio.
