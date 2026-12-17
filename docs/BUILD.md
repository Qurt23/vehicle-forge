# Windows build

Use Python 3.12 x64, MSVC with the C++ workload, CMake, Git and Rust with Cargo. Start at the repository root in PowerShell.

~~~powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r studio/requirements.txt
.venv/Scripts/python tools/regression.py
.venv/Scripts/python studio/main.py
./tools/Build.ps1 -Python .venv/Scripts/python.exe
~~~

Close the editor before rebuilding. The final command compiles the encoder with the Cargo lockfile, then creates dist/VehicleForge/VehicleForge.exe and its adjacent runtime files. Keep the directory together. Use -Offline only after provisioning the Cargo dependencies. Source builds require the encoder in tools. Dependency resolution may require network access.

For the native runtime, place the companion repository in a sibling folder named vise-forge. Use a developer shell.

~~~powershell
cmake -S . -B build/runtime -A x64 -DVISE_INCLUDE_DIR=../vise-forge/sdk/include
cmake --build build/runtime --config Release
ctest --test-dir build/runtime -C Release --output-on-failure
~~~

Check the CMake output for the vehicle_runtime target. Absence of the include directory disables that target. See [local setup](GETTING_STARTED.md).

## Local test pair

The component digests in vehicle_runtime/compatibility.py describe one local Windows Release build of Vise Forge f1256d0 (production binaries built before the documentation-only change) and the companion runtime. They identify binaries for acceptance testing. They do not certify gameplay. A different build must be reviewed and paired as a complete set. Never disable digest checks. Keep runner binaries and native profile files outside Git.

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
./tools/Build.ps1 -Python .venv/Scripts/python.exe
~~~

Use a clean Cargo cache provisioned from the lockfile or add -Offline after the first dependency fetch. The encoder uses the pinned OpenRage revision. The build confines the packager's PATH and checks the collection manifest against the interpreter, its environment and the two local build products. A DLL copied from another application, a changed binary or an unexplained executable aborts packaging. Inspect the environment before retrying. Do not copy a missing DLL from an unrelated installation.

Test dist/VehicleForge as one directory in a separate empty profile. Start VehicleForge.exe and validate Kestrel. Missing prerequisite diagnostics must block native setup only. Never distribute build directories, debug symbols or test caches. The release manifest must bind the exact resulting archives. A rebuild invalidates prior binary clearance.

The paired runtime build is local. Prepare the external native headers in the Vise Forge source checkout first, then point VISE_INCLUDE_DIR at that checkout. Ordinary pull requests use only this repository. No workflow deploys a plugin or runs a game.

## Portable graphical smoke check

On Windows with a working OpenGL display run the command below in PowerShell from the extracted directory. The process opens the bundled synthetic project on a hidden Qt surface, validates its source, visits the editor workspaces and requests a rendered framebuffer. It uses temporary preferences and skips automatic runner detection. It does not launch a runner.

~~~powershell
$check = Start-Process -FilePath .\VehicleForge.exe -ArgumentList '--verify-offline' -Wait -PassThru -WindowStyle Hidden
$check.ExitCode
~~~

Zero means the editor and framebuffer check succeeded. Any other exit code requires investigation. This is separate from native integration and a clean-machine test.


## Developer Preview source launcher

Install [official CPython 3.12 x64](https://www.python.org/downloads/windows/). If python resolves to a different version, pass its full path with -Python. Use the [official Microsoft x64 runtime](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist) if Windows lacks the runtime DLLs. You can use the offline editor with Python and the runtime wheels.

~~~powershell
./tools/Start-Studio.ps1 -VerifyOffline
./tools/Start-Studio.ps1
~~~

The locked wheels, including [PySide6 Essentials](https://pypi.org/project/PySide6-Essentials/6.12.1/) and [Shiboken6](https://pypi.org/project/shiboken6/6.12.1/), are installed directly from PyPI. For a disconnected machine use -WheelDirectory with wheels previously downloaded using the runtime lock. Keep the venv and wheel cache out of source archives. See the [Qt binding license information](https://doc.qt.io/qtforpython-6/licenses.html) for the separately installed packages. A standalone DLL bundle is a separate build output.

For native resource compilation, install [Rust](https://rustup.rs/) and the [Visual Studio C++ Build Tools](https://visualstudio.microsoft.com/downloads/), then run ./tools/Start-Studio.ps1 -BuildEncoder once. It builds the existing locked encoder locally. Use Game Data & Resources afterward for the authorized original resources. The launcher starts Studio.
