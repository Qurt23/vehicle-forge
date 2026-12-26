# Vehicle Forge

**Source preview for Windows x64** · [Original runner setup](docs/ORIGINAL_RUNNERS.md) · [Linux offline editing and builds](docs/LINUX.md)

![Vehicle Forge](assets/branding/banner.svg)

**Developer Preview · Original runners with Vise Forge 0.9.10-forge.1**

Turn a vehicle model into an editable project, preview it in Studio and install it as an independent add-on for a supported original runner. Try the included Kiri ’86 without connecting a game. No account, compiler or runner is needed to edit.

[Illustrated Quick Start](docs/QUICK_START.md) · [Studio guide](docs/WORKSPACE.md) · [Runner compatibility](docs/RUNNER_PROFILES.md) · [Progress and evidence](docs/progress/report.md#category-totals) · [Changes](CHANGELOG.md)

![Vehicle Forge development progress](docs/progress/dashboard.svg)

[Published dashboard](https://raw.githubusercontent.com/zexrox/vehicle-forge/refs/heads/progress-assets/dashboard.svg) · [Published CI report](https://github.com/zexrox/vehicle-forge/blob/progress-assets/report.md) · Check the revision printed on each report.

![Current Studio showing the Kiri ’86 GLB, component tree, editable identity and build controls](docs/screens/editor.png)

**Windows executable sources** · [VehicleForge.exe](tools/studio_entry.c) · [Texture encoder](compiler/texture_dictionary/src/bin/vehicle-texture-encoder.rs) · [Matching inputs, dependencies, licenses and rebuild instructions](docs/DISTRIBUTION.md). Keep the complete source ZIP with the executables.

**Windows runtime terms** · Before using or redistributing the Microsoft runtime portions of the encoder or Vise Forge, agree to the [shared terms](docs/MICROSOFT-RUNTIME.txt). Studio asks once for both packages. The terms leave the GPL and MIT rights to the project code unchanged.

## What you can do

- Drop a GLB or glTF model into the library. Indexed OBJ triangles with explicit normals and UVs can also be imported as geometry only. Inspect geometry, materials and levels of detail (LODs), then adjust the identity, seats, lights, handling and component assignments.
- Choose **Donor Wheels** for the native assembly or **Imported Wheels** for source components with compatible per-component fallback. Review the result in game. The editor approximates native shading.
- Compile and manage separate packages. Phoenix remains the default. Deviant and the [experimental Schafter3 and Itali RSX profiles](docs/MIXED_DONORS.md) have distinct fit and seating requirements. The import report can compare prepared axle geometry. The compiler checks identities and resource conflicts. Configured profiles measure startup metadata capacity before installation. See [local recovery](docs/WORKSPACE.md) if an update is interrupted.
- Use the library to find saved projects, recover autosaves and manage installed vehicles. **System** checks the editor and optional tools independently of runner setup.

## Supported imports

| Input | Preview status |
|---|---|
| GLB / glTF 2.0 | Available. Keep external buffers and textures beside the model. [Import steps](docs/QUICK_START.md#6-import-and-edit-a-vehicle) |
| GTA V Legacy and Enhanced | The included [OPEN vehicle reader](docs/GTA-V.md) converts supported PC models, texture dictionaries, variations and high-detail companions to editable GLB. Keep related files together. Encrypted archives and unsupported layouts need a compatible export. |
| Existing Studio projects | Open the project with its relative files intact. Back it up before moving a workspace. |

## Quick Start

1. Download the [GitHub main source ZIP](https://github.com/zexrox/vehicle-forge/archive/refs/heads/main.zip) using **Code → Download ZIP**.
2. Extract the complete archive to a new local folder.
3. Double-click [**VehicleForge.exe**](docs/WINDOWS_ENTRY.md). Allow about 102 MiB for eight editor libraries on Python 3.12 and 11 MiB for private Python if missing. Verified files can be reused [offline](docs/GETTING_STARTED.md#offline-recovery). In the welcome window, read the runtime terms and choose **Accept and continue** to proceed.
4. In **Runner setup**, choose the [original runner folder](docs/RUNNER_PROFILES.md). Keep **Use Vise Forge (recommended)** selected. Approve the private copy and choose the authorized game folder. Studio verifies the player automatically. No XML export, SixNG or build tools are needed.
5. Drop a supported vehicle archive or model into Studio. Review the vehicle and save your project.
6. Choose **Compile & Install** and check the destination. After installation, select **Launch Game**. Load a save and use F4 to find the vehicle in the spawner.

**Updating** — Close Studio and the game. Extract the newer source into a fresh folder and start it there. Keep your workspace, original files and previous folder until you have checked any linked launchers. Compatible cached tools can be reused. Automatic updates are planned for beta.

## Runner compatibility

Use a complete original Windows x64 installation and your authorized title 1.0.2.1 files. Studio prepares a private copy and verifies all six files of the selected integration. Vise Forge is the default. Official VISE 0.9.7 is available as a fallback. The two tested builds need no runner download, source checkout, executable patches, diagnostic plugin or development tools. Allow about **4.5 GiB per runner profile on the game volume** plus workspace, cache and staging space. The game drive must support Windows hardlinks, normally on NTFS. See [storage and recovery](docs/GETTING_STARTED.md).

| Original runner with Vise Forge | [Local gameplay evidence](docs/ORIGINAL_RUNNERS.md#evidence-and-limits) · title 1.0.2.1 |
|---|---|
| LARP More Better 0.8.1 | Standard x64 executable. Six add-ons alongside 327 originals. Setup also works without an existing `lmb.toml`. The alternate Zen build is outside this test. |
| VODKA 0.9.0 | Standard x64 executable. Six add-ons alongside 327 originals. Leave the installer lock in place. |
| Other profiles | Existing approved profiles stay separate. Previous VODKA 0.8.1 sessions used a different setup. PascalVODKA remains experimental. |

**Player setup.** Studio checks the cache first. On a fresh supported installation it acquires the separate [Vise Forge 0.9.10-forge.1 archive](docs/RELEASE.md#vise-forge-player-distribution) (4.53 MiB) and verifies it before use. The fork reads the startup document in game. No XML export is needed on these two builds. Existing profiles keep their version. [Official VISE 0.9.7](docs/GETTING_STARTED.md#choose-a-vise-version) still needs readable original startup data or an authorized export. Official VISE 0.9.10 cannot substitute for the fork.

### Play with Studio closed

In **Runner setup**, choose **Save Play shortcut…** for your prepared profile. Keep the extracted folder and use the new shortcut after closing Studio. The original launcher’s Play button still starts the ordinary installation. Deleting the shortcut undoes the link. See [Play settings, updates and earlier launcher profiles](docs/PERSISTENT_PLAY.md).

## In Studio and in game

See the [illustrated workflow](docs/QUICK_START.md) and [historical gameplay evidence](docs/PERSISTENT_PLAY.md). These captures show the local editor. The [local gameplay and Windows checks](docs/ORIGINAL_RUNNERS.md#evidence-and-limits) cover both supported original executables with Vise Forge. The local checks used the full player archive from a local folder.

## Checking a new import

Use **Source** to see the original model and **High**, **Medium** or **Distant** to inspect fitted surfaces. The fitted views use the compiler’s wheel selection and progressive mesh reduction. Native donor parts, glass, lighting and animations still need an in-game check. If Studio reports missing shared textures, supply the matching same-edition dictionaries and reimport. [Integration evidence and limits](docs/INTEGRATION.md)

## Development status

[How progress is calculated](docs/PROGRESS.md) · [Roadmap](ROADMAP.md) · [Build guide for developers](docs/BUILD.md)

Work remains on deformation, breakable glass, handling coverage, collision, universal donors, animated components and [lighting](https://github.com/zexrox/vehicle-forge/issues/14). Preview colours, reflections and wheel motion still need verification on additional assets. The [source ZIP](docs/DISTRIBUTION.md) includes the Windows starter and Rust texture encoder with their corresponding sources and notices.

## Contributions

Bug reports, compatibility results, code and documentation are welcome. Include the runner and SDK versions, reproduction steps and sanitized logs where possible.

- [Contributing and testing](CONTRIBUTING.md) · [Developer guide](docs/DEVELOPER.md)
- [Open issues](https://github.com/zexrox/vehicle-forge/issues) · [Roadmap](ROADMAP.md) · [Research tools](research/README.md)
- [Support](SUPPORT.md) · [Security](SECURITY.md) · [Community guidelines](CODE_OF_CONDUCT.md)

## License and credits

Vehicle Forge's original code is [GPL-3.0-only](LICENSE), copyright © 2026 zexrox. Vise Forge is a separate MIT-licensed project. See [third-party notices](THIRD_PARTY_NOTICES.md) and [credits](CREDITS.md), including SixNG and OpenRage.

**Kiri ’86 – Low poly model** by [Daniel Zhabotinsky](https://sketchfab.com/DanielZhabotinsky), [original model on Sketchfab](https://sketchfab.com/3d-models/kiri-86-low-poly-model-5c17c582ef9549798f694b660feea42a), licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The original GLB and embedded textures are unchanged. The Studio configuration and local native conversion are Vehicle Forge adaptations. See [asset details](examples/kiri86/README.md).

Independent community project with no affiliation with Rockstar Games, Take-Two Interactive or upstream VISE maintainers.
