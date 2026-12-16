# Game Data & Resources

Vehicle Forge and Vise Forge use local, authorized inputs. Neither repository supplies a game, a component catalog, an original changeset or machine-specific profiles. Selecting a folder does not grant permission to use its contents. Use a dedicated folder you control. Do not select an untrusted share.

## Vehicle Forge

Use **Local setup → Game Data & Resources** or **Settings → Game Data & Resources**. The Vehicle Forge menu also opens the manager directly. Skip setup to work offline.

1. Choose **New** or edit an existing profile. Browse to your game data directory. Discovery reads files inside that tree without launching executables. **Discover** rescans and replaces the form selections. With multiple matches, select one manually.
2. Select a title executable for build 1.0.2.1. The build is detected by digest. Keep the matching packs.rpf and levels.rpf next to it. The compiler reads verified sections for the three reference fragments, vehicle information and the stock index. Independent handling additionally requires the original data.rpf beside the title.
3. Select an authorized unmodified component catalog PSO and the original XML for common:/changesets/ccs_core_vehicle_nonrpf.meta. The component linker needs the donor hierarchy, LOD records and schemas. The changeset builder preserves seven original declarations before adding streaming entries. Loose files are identified by size and SHA-256, regardless of filename. See compiler/reference_data.py for the exact build fingerprints. There is no verified automatic exporter for these two files. If you have only packed archives, leave the fields blank and continue offline.
4. Optionally select the folder containing the two Vise Forge profiles described below. **Check files** detects missing paths and mismatched inputs. Archive presence alone does not establish compatibility.
5. **Save and activate** stores even a partial configuration. **Prepare / regenerate** validates the original inputs, reconstructs the local reference fragments, checks the matching skeletons and computes the stock identity list. The compiled texture encoder is required for native compilation. A failed preparation does not replace a previously completed cache.
6. To switch, select a profile and save it. Changing the title, catalog or XML path selects a separate cache. Regenerate after changing files in place. Remove deletes only the configuration entry. It leaves source files, generated caches and installations untouched. Finish builds and close the game before switching profiles.

Offline features include editing GLB/glTF projects, materials, component assignments and supported handling settings, validating source structure and exchanging source packages. Without a prepared index a source check cannot certify stock collisions. Native compilation, installation, startup assembly, spawning and handling measurements require the relevant verified inputs and a compatible isolated host. A successful build alone does not prove gameplay.

## Shared local format

The active selector lives in %LOCALAPPDATA%/VehicleForge/GameData/profiles-v1.json. The UTF-8 object has integer schema 1, active (a profile name or an empty string) and profiles (a dictionary keyed by name). Each profile has build set to 1.0.2.1, and directory, title, catalog, changeset and vise. Each path is an absolute local path or an empty string. The build field identifies the target contract. It does not certify the selected executable. Cache indexes live in GameData/reference-*.json and reconstructed data lives in VehicleForge/References. The legacy reference-v1.json is used until the first named configuration is saved. Neither profiles nor caches belong in Git, a source exchange or a binary distribution.

## Vise Forge

Vise Forge consumes only the active build and vise folder. It does not load other game paths or launch anything from this document. It checks both the build profile 1.0.2.1.json and the native mapping natives.1.0.2.1.json against pinned hashes. The ordinary core still reads the existing relative profiles directory inside the isolated host. Neither runner ABI nor startup order changes.

From a Vise Forge checkout on Windows use PowerShell 7. Use a trusted upstream checkout as described in the Vise Forge build guide or select the two authorized files directly. The explicit source has priority over the shared active profile, then the standalone local cache. No Studio installation is required.

~~~powershell
# Standalone setup with a folder containing the two original files
./tools/Prepare-Profiles.ps1 -Source $ProfileDirectory
# Or use the active Studio selection
./tools/Prepare-Profiles.ps1
# Test using the verified cache
./tools/Build.ps1
# Optional, with the authorized isolated runner stopped and its core already installed
./tools/Prepare-Profiles.ps1 -RunnerRoot $IsolatedRunnerDirectory
~~~

The local test cache is %LOCALAPPDATA%/ViseForge/profiles. It also contains the repository's public schema.json for the offline loader tests. The runner command copies only the two verified profiles into its profiles folder and refuses conflicting files. It does not install an adapter or change the runner executable. To override a shared selection for this operation add -Source with your explicit profile folder. Do not point the command at your original installation. Close all sessions and investigate mismatches before trying again. An offline build with no configured profiles uses the portable subset only.
