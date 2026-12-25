# Vehicle Forge

**Source ZIP status** — Studio opens without a runner. This branch can prepare [verified original VODKA 0.9.0 and LARP More Better 0.8.1 installations](docs/ORIGINAL_RUNNERS.md) in a private folder without developer tools. The game drive needs hardlink support. This path remains experimental. [Earlier player evidence](docs/RUNNER_PROFILES.md#private-host-evidence)

![Vehicle Forge](assets/branding/banner.svg)

**Developer Preview · Windows x64 · local candidate, not yet published**

Turn a vehicle model into an editable project, preview it in Studio and install it as an independent add-on for a compatible, adapted runner. Try the included Kiri ’86 without connecting a game. No account, compiler or runner is needed to edit.

[Illustrated Quick Start](docs/QUICK_START.md) · [Studio guide](docs/WORKSPACE.md) · [Runner compatibility](docs/RUNNER_PROFILES.md) · [Progress and evidence](docs/progress/report.md#category-totals) · [Changes](CHANGELOG.md)

![Vehicle Forge development progress](docs/progress/dashboard.svg)

[Published dashboard](https://raw.githubusercontent.com/zexrox/vehicle-forge/refs/heads/progress-assets/dashboard.svg) · [Published CI report](https://github.com/zexrox/vehicle-forge/blob/progress-assets/report.md) · The published view will differ until this candidate ships.

![Current Studio showing the Kiri ’86 GLB, component tree, editable identity and build controls](docs/screens/editor.png)

## What you can do

- Drop a GLB or glTF model into the library. Indexed OBJ triangles with explicit normals and UVs can also be imported as geometry only. Inspect geometry, materials and levels of detail (LODs), then adjust the identity, seats, lights, handling and component assignments.
- Choose **Donor Wheels** for the native assembly or **Imported Wheels** for source components with compatible per-component fallback. Review the result in game. The editor approximates native shading.
- Compile and manage separate packages. Phoenix and Deviant are the current reference donors. The import report can compare prepared axle geometry. The compiler checks identities and resource conflicts. Configured profiles measure startup metadata capacity before installation. See [local recovery](docs/WORKSPACE.md) if an update is interrupted.
- Use the library to find saved projects, recover autosaves and manage installed vehicles. **System** checks the editor and optional tools independently of runner setup.

## Supported imports

| Input | Preview status |
|---|---|
| GLB / glTF 2.0 | Available. Keep external buffers and textures beside the model. [Import steps](docs/QUICK_START.md#6-import-and-edit-a-vehicle) |
| GTA V Legacy and Enhanced | The included [OPEN vehicle reader](docs/GTA-V.md) converts supported PC models, texture dictionaries, variations and high-detail companions to editable GLB. Keep related files together. Encrypted archives and unsupported layouts need a compatible export. |
| Existing Studio projects | Open the project with its relative files intact. Back it up before moving a workspace. |

## Quick Start

1. Download the [GitHub main source ZIP](https://github.com/zexrox/vehicle-forge/archive/refs/heads/main.zip) using **Code → Download ZIP**. This link returns the previous version until the update is published.
2. Extract the complete archive to a new local folder.
3. Double-click **Start Vehicle Forge.cmd**. Allow about 102 MiB for eight editor libraries on Python 3.12 and 11 MiB for private Python if missing. Verified files can be reused [offline](docs/GETTING_STARTED.md#offline-recovery).
4. In **Runner setup**, choose the [original runner folder](docs/RUNNER_PROFILES.md). Review preparation and approve the exact player with [VISE 0.9.7](https://github.com/letilav0/VISE/releases/tag/v0.9.7). Select the original game folder and use clear resources or your authorized `ccs_core_vehicle_nonrpf.meta` or equivalent XML export. The [included image encoder](compiler/prebuilt/NOTICES.md) needs no developer tools.
5. Drop a supported vehicle archive or model into Studio. Review the vehicle and save your project.
6. Choose **Compile & Install** and check the destination. After installation, select **Launch Game**. Load a save and use F4 to find the vehicle in the spawner.

**Updating** — Close Studio and the game. Extract the newer source into a fresh folder and start it there. Keep your workspace, original files and previous folder until you have checked any linked launchers. Compatible cached tools can be reused. Automatic updates are planned for beta.

## Runner compatibility

Select the original Windows x64 installation. Studio can reuse verified player files without developer tools. Confirm the player and original VISE 0.9.7 pairing for this installation. If Studio reports **Offline editing only**, choose a previously prepared installation or continue editing. The source ZIP contains no third-party player. See [setup, storage and recovery](docs/RUNNER_PROFILES.md). Use **Launch Game** for the separate player.

| Original VISE 0.9.7 | [Private host gameplay with six files](docs/RUNNER_PROFILES.md#private-host-evidence) |
|---|---|
| LARP More Better 0.8.1 | Spawning, entering, driving and exiting confirmed for three vehicles. Linked Play uses a separate Forge launcher profile. |
| VODKA 0.9.0 | Spawning, entering, driving and exiting confirmed for four configurations through the Studio launch path. |
| Other profiles | Existing approved profiles stay separate. Previous VODKA 0.8.1 sessions used a different setup. PascalVODKA remains experimental. |

### Play with Studio closed

Keep the source folder and the prepared environment. Use the Play target shown after linking an eligible launcher. See [Persistent Play](docs/PERSISTENT_PLAY.md) for LMB's separate folder, original settings, updates and recovery. Developer diagnostics are optional and off for new player profiles.

## In Studio and in game

See the [illustrated workflow](docs/QUICK_START.md) and [historical gameplay evidence](docs/PERSISTENT_PLAY.md). These captures show the local editor. No fresh gameplay acceptance is claimed for this candidate.

## Checking a new import

Use **Source** to see the original model and **High**, **Medium** or **Distant** to inspect fitted surfaces. The fitted views use the compiler’s wheel selection and progressive mesh reduction. Native donor parts, glass, lighting and animations still need an in-game check. If Studio reports missing shared textures, supply the matching same-edition dictionaries and reimport. [Integration evidence and limits](docs/INTEGRATION.md)

## Development status

[How progress is calculated](docs/PROGRESS.md) · [Roadmap](ROADMAP.md) · [Build guide for developers](docs/BUILD.md)

Work remains on deformation, breakable glass, handling coverage, collision, universal donors, animated components and [lighting](https://github.com/zexrox/vehicle-forge/issues/14). Preview colours, reflections and wheel motion still need verification on additional assets. The source ZIP is the only planned preview distribution.

## Contributions

Bug reports, compatibility results, code and documentation are welcome. Include the runner and SDK versions, reproduction steps and sanitized logs where possible.

- [Contributing and testing](CONTRIBUTING.md) · [Developer guide](docs/DEVELOPER.md)
- [Open issues](https://github.com/zexrox/vehicle-forge/issues) · [Roadmap](ROADMAP.md) · [Research tools](research/README.md)
- [Support](SUPPORT.md) · [Security](SECURITY.md) · [Community guidelines](CODE_OF_CONDUCT.md)

## License and credits

Vehicle Forge's original code is [GPL-3.0-only](LICENSE), copyright © 2026 zexrox. Vise Forge is a separate MIT-licensed project. See [third-party notices](THIRD_PARTY_NOTICES.md) and [credits](CREDITS.md), including SixNG and OpenRage.

**Kiri ’86 – Low poly model** by [Daniel Zhabotinsky](https://sketchfab.com/DanielZhabotinsky), [original model on Sketchfab](https://sketchfab.com/3d-models/kiri-86-low-poly-model-5c17c582ef9549798f694b660feea42a), licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The original GLB and embedded textures are unchanged. The Studio configuration and local native conversion are Vehicle Forge adaptations. See [asset details](examples/kiri86/README.md).

Independent community project with no affiliation with Rockstar Games, Take-Two Interactive or upstream VISE maintainers.
