# Vehicle Forge

![Vehicle Forge — Import. Build. Drive.](assets/branding/banner.svg)

**Developer Preview · v0.1.0-dev.1 · Windows x64 · GPL-3.0-only for original code**

Copyright © 2026 zexrox. See the [GNU GPL version 3](LICENSE) and
[third-party notices](THIRD_PARTY_NOTICES.md) for separately licensed components.
Vise Forge is a separate MIT-licensed project.

[First project](docs/GETTING_STARTED.md) · [Build](docs/BUILD.md) · [Architecture](docs/ARCHITECTURE.md) · [Contribute](CONTRIBUTING.md)

Import a glTF vehicle, inspect its geometry and materials, and prepare a package for an isolated native session. The included Kestrel is an original four-wheel training model. Open it in the editor without installing a game.

![Kestrel in the Vehicle Forge OpenGL editor](docs/screens/editor.png)

A native add-on has its own identity, streamed resources and vehicle definition. It can coexist with the original template instead of taking its slot. Vehicle Forge separates the editable source package from the local native output. This keeps imported projects portable without embedding the title resources that supply compatible component and handling references.

[Workspace tour](docs/WORKSPACE.md) · [First contributor change](docs/DEVELOPER.md) · [Resource preparation](docs/RESOURCES.md) · [Vise Forge](https://github.com/zexrox/vise-forge)


## Launch the source preview on Windows

Install [Python 3.12 x64](https://www.python.org/downloads/windows/) and, if needed, the
[official Microsoft Visual C++ x64 Redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist).
Open PowerShell in your Vehicle Forge source checkout.

~~~powershell
./tools/Start-Studio.ps1
~~~

The launcher installs the hash-pinned runtime wheels from PyPI into the local .venv and starts the editor. The source repository includes the launcher and synthetic Kestrel project. Qt, Python, the Microsoft runtime and wheels come from their own distributors. Native package compilation and game launch also require the local prerequisites in the [build guide](docs/BUILD.md).

## Try Kestrel

Use Windows x64, Python 3.12 and an OpenGL-capable display. Follow the [build guide](docs/BUILD.md) for a clean environment. Start studio/main.py with the environment interpreter. Choose the sample in Local setup, orbit the model and run Validate project. No game, SDK profiles or developer exports are needed for this exercise.

Auto Import reads supported GLB and glTF meshes. Inspect the inferred orientation, wheel labels, materials, component assignments and three detail tiers before accepting repairs. Source validation checks the project and reports issues. Native preflight examines the generated structures separately. The offline preview cannot certify reflected paint, collisions or occupant motion.

![Material inspection](docs/screens/materials.png)

## From a project to a package

Use a distinct internal identifier and confirm redistribution rights before sharing source assets. Select LARP City or Vodka, choose an authorized game directory, then review the automatic preparation results. Manual selection stays under Advanced. Compile builds local resources. Compile and install also updates the selected library. Rebuild startup with the host stopped. Use the companion menu to check registration before spawning.

Five handling values have bounded compiler mappings. The [workspace guide](docs/WORKSPACE.md) lists the exact limits and explains why a successful build cannot confirm driving behavior. Other parameters, arbitrary donor compatibility and complete entity retirement remain experimental or unverified.

![Component assignments](docs/screens/components.png)

## Start with Kestrel

1. Build the Windows application using the [build instructions](docs/BUILD.md).
2. Open **Vehicle Forge → Local setup** and select **Open Kestrel when finished**. You can also open [kestrel.vehicle](examples/kestrel/kestrel.vehicle) directly.
3. Inspect the wheel roots, material classes and private handling settings. Save a copy before changing the example.
4. For native compilation, prepare authorized inputs as described in [Local setup](docs/GETTING_STARTED.md).

## Current scope

| Workflow | Status |
| --- | --- |
| Source import, project editing and offline inspection | Available |
| Native compiler and local installation | Requires matching local reference inputs |
| Host startup and entity management | Experimental, awaiting release-pair acceptance |
| Distribution | Source only. Build native components locally. |

The [Vise Forge companion](https://github.com/zexrox/vise-forge) supplies the in-game menu. Local output may contain data derived from licensed inputs. Share only source assets you have permission to redistribute.

See [security policy](SECURITY.md), [known limitations](ROADMAP.md) and [third-party notices](THIRD_PARTY_NOTICES.md). An independent community project with no affiliation with Rockstar Games, Take-Two Interactive or upstream VISE maintainers.

[Developer interfaces](docs/API.md)

## Project workflow

![Workflow](assets/branding/flow.svg)

[Developer guide](DEVELOPMENT.md) · [Decisions](docs/DECISIONS.md) · [Support](SUPPORT.md) · [Community](CODE_OF_CONDUCT.md)

## Game Data & Resources

Open **Settings → Game Data & Resources** or the first-launch assistant and choose your authorized game data folder. Studio prepares supported inputs automatically. If only native archives are available, the original catalog and changeset may still require provider access. Manual paths are under Advanced. The compiler reconstructs local references outside this checkout. GLB/glTF editing and source checks work without game data. Native builds require matching inputs. See [local setup and storage](docs/RESOURCES.md).

## Runner compatibility

LARP City and Vodka 0.7.2 are the two runner families. Private gameplay results and pending public build checks are listed in the [release notes](docs/RELEASE.md).

## From source asset to native session

![Import, configure, validate, compile, install, spawn and drive](assets/branding/workflow.svg)

![Component boundaries](assets/branding/architecture.svg)

![Startup lifecycle](assets/branding/lifecycle.svg)

The editor and source exchange work offline. Native compilation needs the original component catalog and compatible title resources. Startup also requires the seven-entry original changeset. A runner installation alone does not establish that those inputs are readable. Use authorized local data only. See [exact inputs and advanced fallback](docs/RESOURCES.md).

| Host family | Earlier private testing | This public candidate |
| --- | --- | --- |
| LARP City | Registration, driving, independent handling | Native acceptance pending |
| Vodka 0.7.2 | Same scope plus five handling comparisons | Native acceptance pending |

Use Windows x64 and a compatible build 1.0.2.1 for native work. Only a verified adapter with startup ABI 1 can supply the early notification. A recognized stock Vodka executable alone cannot do so.

[Developer quick start](docs/DEVELOPER.md) · [Interfaces](docs/API.md) · [Windows build](docs/BUILD.md) · [Roadmap](ROADMAP.md) · [Security](SECURITY.md) · [Release notes](docs/RELEASE.md)

![Contributors welcome](assets/branding/contributors.svg)
