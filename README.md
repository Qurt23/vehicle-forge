# Vehicle Forge

![Vehicle Forge — Import. Build. Drive.](assets/branding/banner.svg)

**Developer Preview · v0.1.0-dev.1 · Windows x64 · MIT for original code**

[First project](docs/GETTING_STARTED.md) · [Build](docs/BUILD.md) · [Architecture](docs/ARCHITECTURE.md) · [Contribute](CONTRIBUTING.md)

Import a glTF vehicle, inspect its geometry and materials, and prepare a package for an isolated native session. The included Kestrel is an original four-wheel training model. Open it in the editor without installing a game.

![Vehicle Forge welcome screen rendered by the desktop application](assets/branding/welcome.png)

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
| Binary distribution | Withheld pending licensing, security and native verification |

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
