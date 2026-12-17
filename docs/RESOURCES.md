# Game Data & Resources

Vehicle Forge and Vise Forge use local, authorized inputs. Neither repository supplies a game, a component catalog, an original changeset or machine-specific profiles. Selecting a folder does not grant permission to use its contents. Use a dedicated folder you control. Do not select an untrusted share.

## Vehicle Forge

Use **Local setup → Game Data & Resources** or **Settings → Game Data & Resources**. The Vehicle Forge menu also opens the manager directly. Skip setup to work offline.

1. Choose **Choose game data folder** and select the authorized directory for your build. In Settings use **Browse** or **Scan and prepare**. Studio identifies the supported executable by its hash. It never runs executables during discovery. An unambiguous selection triggers preparation automatically. Select the compatible runner on the next wizard page.
2. Keep the matching packs.rpf and levels.rpf next to the executable. Studio verifies the known archive streams, reconstructs the three reference fragments and vehicle information and reads the stock identity index. Independent handling additionally requires the corresponding data.rpf.
3. Read the result before compiling. **Partial setup** means the stock references are available but the native startup inputs are incomplete. Offline editing still works. A partial scan leaves an existing complete selection in place. Do not treat a cache entry as proof of native registration.
4. Only use **Advanced** to resolve ambiguity, choose files available outside the scanned folder or select separate Vise Forge mappings. **Prepare from selected files** validates each supplied original and supports the same partial preparation as the folder scan. For the same title, a rescan of the saved profile revalidates and reuses an existing Advanced selection when the scan has no match for that input. **Save and activate** changes profiles without generating missing files. Keep the editor idle and close the game before switching. Removing a profile never deletes source files or installations.

### What the selected folder must expose

| Input | Origin and use | Supported preparation |
| --- | --- | --- |
| Vehicle references | Build-specific sections in levels.rpf and packs.rpf supply fragments, skeletons, wheels, shader information and the stock index. | The local stream reader checks each decoded length and hash. No prior model exports are needed. |
| Baseline component catalog | A 581576-byte PSIN file with LSCH metadata supplies the original component hierarchy, groups, native field definitions and LOD associations. The compiler generates the extra add-on rows from that baseline. | Read a matching exposed original or reassemble its verified 458752-byte prefix and 122824-byte suffix. Historical preparation joined a decoded PSIN prefix and a stored continuation from levels.rpf. The catalog member name is unresolved. Request the complete read-only PSO or both verified sections from the build provider. |
| Original vehicle changeset | The logical engine resource common:/changesets/ccs_core_vehicle_nonrpf.meta contains seven stock declarations. The compiler generates the extended changeset, retaining the stock declarations and appending the add-on resources. | The original 1590-byte common.rpf export and the earlier 1594-byte baseline differ only in whitespace. Both have exact supported fingerprints. Supply either version directly in provider output, without reformatting. |

Exposed files can be anywhere under the selected folder. Matching uses the actual bytes. If your authorized provider already supplies an ordinary unencrypted ZIP, Studio also recognizes stored and deflated entries there. You do not need to create a ZIP. It reads only candidates of known sizes, never extracts archive paths and never opens encrypted members. Limits are 64 MiB per ZIP, 4096 entries and a 32 MiB read budget for candidate entries per ZIP. Nested archives are unsupported. Verified inputs are cached in GameData/VerifiedInputs outside the checkout.

**If you only have native archives:** No approved direct reader for these two inputs is integrated. Selecting a directory with only native archives does not prepare these two inputs. Ask the authorized build provider for read-only access to the matching baseline component PSO and original logical changeset, or a supported resource export containing them. Place the exposed data within the selected folder and rescan. Do not substitute add-on output, another build's catalog or a manually written XML. The SHA-256 values are in [reference_data.py](../compiler/reference_data.py) and [provider_inputs.py](../compiler/provider_inputs.py).

### Read-only provider exports

[OpenRage documents RPF9 extraction by entry](https://github.com/ragetools/openrage/blob/main/docs/features/File_Support.md#gta-vi). If your build provider authorizes reading and exporting the entry and supplies supported access, use the unmodified file export for the stock changeset in common.rpf. A viewer's XML save or conversion may change the bytes. A 1590-byte export is usable when its SHA-256 matches. The export path has not been tested end to end with OpenRage on an authorized copy of this build.

The complete catalog was assembled from two sections of levels.rpf. An entry export of the first PSO section alone is incomplete. OpenRage's documented entry export does not establish a selector or export contract for the continuation. Ask the authorized provider for the full PSO or both exact decoded sections. An interface that can only open the changeset by logical path is sufficient for the XML, while the catalog still needs its separate export.

Place both exports in a folder under the selected GameData tree and run **Scan and prepare**. Keep the matching executable and its archives in the selected tree. For a complete PSO and XML outside that tree, use **Advanced** to select each file. For two catalog sections, expose both under the scanned tree as loose files or in supported provider ZIPs. Matching uses sizes and hashes so provider-assigned filenames work. The setup only reads exported bytes and never invokes an archive tool.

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

## Runner compatibility

LARP City and Vodka 0.7.2 are the two runner families. Private gameplay results and pending public build checks are listed in the [release notes](RELEASE.md).
