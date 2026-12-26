# Game Data & Resources

Vehicle Forge and Vise Forge use local, authorized inputs. Neither repository supplies a game, a component catalog, an original changeset or machine-specific profiles. Selecting a folder does not grant permission to use its contents. Use a dedicated folder you control. Do not select an untrusted share.

## Vehicle Forge

Use **Runner setup** for game installation. You can choose **Work offline** to edit without game resources.

1. Select the compatible runner first. When asked, choose **Select original game files…** and select the authorized directory for your build. Studio identifies the title by its hash without executing it. With VISE 0.9.7 select **Use clear files only** for readable data. If you have configured a local provider, check the permission scope before allowing access.
2. Keep the matching packs.rpf and levels.rpf next to the executable. Studio verifies the known archive streams, reconstructs the reference fragments and vehicle information, and prepares the component catalog prefix and stock identity index. Independent handling additionally requires the corresponding data.rpf.
3. Read the result before compiling. **Partial setup** means the stock references are available but the native startup inputs are incomplete. Offline editing still works. A partial scan leaves an existing complete selection in place. Do not treat a cache entry as proof of native registration.
4. Only use **Advanced** to resolve ambiguity, choose files available outside the scanned folder or select separate Vise Forge mappings. **Prepare from selected files** validates each supplied original and supports the same partial preparation as the folder scan. For the same title, a rescan of the saved profile revalidates and reuses an existing Advanced selection when the scan has no match for that input. **Save and activate** changes profiles without generating missing files. Keep the editor idle and close the game before switching. Removing a profile never deletes source files or installations.

### What the selected folder must expose

| Input | Origin and use | Supported preparation |
| --- | --- | --- |
| Vehicle references | Build-specific sections in levels.rpf and packs.rpf supply fragments, skeletons, wheels, shader information and the stock index. | The local stream reader checks each decoded length and hash. No prior model exports are needed. |
| Component catalog input | The first 458752 bytes contain the complete PSIN component pools and LSCH schema consumed by the linker. The remaining 122824 bytes are outside those sections. | On the supported build, Studio reads seven unencrypted zlib streams from the authorized levels.rpf. It verifies all stream hashes and the decoded prefix fingerprint. A separately supplied exact prefix or complete 581576-byte PSO also works. |
| Original vehicle changeset (VISE 0.9.7) | The logical engine resource common:/changesets/ccs_core_vehicle_nonrpf.meta supplies the original seven declarations. The compiler appends add-on resources to that document. | Studio accepts either known original fingerprint or UTF-8 XML whose canonical SHA-256 matches the same stock document. Formatting-only exports therefore work. Changed values, declarations, or their order are rejected. |
| Original archive (experimental VISE 0.9.10) | Preparation only. Studio generates a VISE patch with streaming and handling changes for the original changeset. | [Verification](../vehicle_runtime/layered_startup.py) requires title 1.0.2.1 and the exact original `common.rpf` size and SHA-256. No manual XML export is required. |

For the default 0.9.7 path, exposed files can be anywhere under the selected folder. Matching by exact size and SHA-256 works with arbitrary provider filenames. For a formatting-only export, use **ccs_core_vehicle_nonrpf.meta** or **ccs_core_vehicle_nonrpf.xml**, including inside a provider ZIP, or select it under **Advanced**. Studio caps these XML reads at 16 KiB, rejects DTDs and XML extensions and compares the complete parsed document to the pinned canonical SHA-256. Provider ZIPs must be ordinary unencrypted exports. Studio never extracts archive paths and never opens encrypted members. Limits are 64 MiB per ZIP, 4096 entries and a 32 MiB read budget for candidate entries per ZIP. Nested archives are unsupported. Verified inputs are cached in GameData/VerifiedInputs outside the checkout.

### Protected startup file

The included encoder converts images only. The source preview can read verified clear inputs. It cannot open a protected startup document by itself. Building the image encoder or changing runners does not grant access.

For **VISE 0.9.10 (experimental)**, use a [separate profile](GETTING_STARTED.md#choose-a-vise-version). This mode requests no protected read or external provider. If the original archive fails verification, check the selected installation. Play and shortcuts are blocked after [native startup failures](ORIGINAL_RUNNERS.md#evidence-and-limits) on both runners. For Play, choose a 0.9.7 profile with authorized original startup data.

For **VISE 0.9.7**, use a readable original or follow these steps.

1. Ask your authorized provider for the unmodified `common:/changesets/ccs_core_vehicle_nonrpf.meta` for title 1.0.2.1. An existing equivalent XML or an ordinary ZIP containing the export works too. Do not select a generated add-on changeset.
2. Choose **Select META/XML file…** once. Alternatively, place the authorized file in `GameData/Exports` inside your chosen workspace before scanning. This folder accepts `ccs_core_vehicle_nonrpf.meta`, `ccs_core_vehicle_nonrpf.xml`, `000012290.xml` and provider ZIPs. Leave the game directory untouched.
3. Studio verifies the complete document, caches it and reuses it on subsequent scans. If a previously prepared stock copy is still indexed for this title, Studio can recover it after rechecking the file digest and original snapshot. A changed archive invalidates an archive-bound copy. A provider is contacted only with explicit permission.

If no readable original is available, offline editing and partial preparation remain available. Native installation and Play stay blocked on 0.9.7. Neither the pre-staged vehicle definitions nor the component catalog supplies the original seven startup declarations. [Startup data flow](ARCHITECTURE.md#startup-data) explains the distinction.

The shared `LocalGameResources` provider uses measured streams for the reference fragments, component pools, vehicle information, the 327 original identities and handling. Compatible additional donor tiers are prepared on demand. No game executable is launched during resource preparation.

Generated inputs and provenance records are stored in the workspace
`GameData/VerifiedInputs` directory, with prepared vehicle references in
`References`. Archive-derived cache records identify the original files
and their size, modification and file identity metadata; a changed file
invalidates that prepared cache and triggers targeted revalidation. Cached
payloads retain their existing content fingerprint checks. Independently
supplied verified exports remain valid fallback inputs. Older prepared
resource indexes receive a one-time verification when using the updated
wizard. Full setup additionally checks the verified stock handling resource;
offline editing and supported partial compile preparation remain available.

### SixNG as an external preparation tool

[SixNG](https://github.com/holdmysocks/SixNG) is independently available under
GPL-3.0-only. A separate SixNG installation is optional. Use only outputs
you are authorized to obtain and use. See
[Third-party notices](../THIRD_PARTY_NOTICES.md) for attribution.

Before starting Studio, set `VEHICLE_FORGE_SIXNG_OUTPUT` to the absolute
directory containing an authorized SixNG `toc_files` tree for this build.
Run **Scan and prepare**. If the stock XML is still needed, Studio checks
`toc_files/common/index.jsonl` for row 173 and verifies the associated
XML using the normal stock checks before caching it. Advanced remains available.
Studio detects sixng.exe in SIXNG_HOME, PATH or the default Cargo bin directory
for setup guidance. Reading existing output works without the executable.
The source ZIP does not run an external extractor. An existing indexed export contains
`toc_files/common/000012290.xml`, row 173, with 1,590 bytes. Its contents must match the verified original. See the read-only export section below for the expected SHA-256.

### Optional local stock provider

Vehicle Forge implements the client side of a read-only provider contract.
This requires a separate authorized provider with access to the unmodified
logical resource for the selected installation. Neither runner currently
ships this endpoint. Setting a port alone cannot make an archive readable.

Start the provider against the intended stock installation before launching
Studio. Set `$env:VEHICLE_FORGE_STOCK_PORT = '8765'` in the same PowerShell
session, substituting the provider's port. Run **Scan and prepare**.
Confirm the authorization prompt only if the selected game resources and the
provider's access are authorized. Confirmation is valid for this scan and
configured port only. Declining still allows preparation from clear local
inputs and existing verified exports. Programmatic callers must explicitly
pass the approved port as `authorized_provider_port` to `discover`.
With one verified title and no exposed changeset, Studio requests
`GET /v1/stock/1.0.2.1/common/changesets/ccs_core_vehicle_nonrpf.meta`
from IPv4 loopback only. No local paths, credentials or package data are sent.
Remove the setting with `Remove-Item Env:VEHICLE_FORGE_STOCK_PORT`.

Provider implementers must bind locally, enforce authorization independently,
and serve the original resource before any add-on overrides. Return HTTP 200
with Content-Length and 1–16384 uncompressed bytes, or a failure status when
access or stock identity cannot be established. Redirects and transfer
encodings are rejected. Only bytes passing the existing stock checks enter
VerifiedInputs. A failed request leaves Advanced selection available.
The integration test uses a synthetic loopback service. Live stock access
through this endpoint remains unverified.

### Read-only provider exports

[OpenRage documents read-only RPF9 entry extraction](https://github.com/ragetools/openrage/blob/main/docs/guides/GTA_VI_Modding.md). With an archive provider that grants export access, open the authorized common.rpf and select the stock changeset entry. The recorded entry in the tested 1.0.2.1 common.rpf is TOC index **173** (file offset **0x12290**, inflated length **1590**). OpenRage accepts decimal entry indexes. Confirm those entry details in the provider before exporting. Use **Extract** for the raw document, or save the same stock document as UTF-8 XML. The raw export's SHA-256 is 419b78c9b4c1429e64c7a98a7303f0ea8d1565303641aa4dff642d84ec9738a3. If authorized decoded entry access is unavailable, ask the provider for the export of that entry. This study confirmed the entry metadata and that the archive extent is not a clear XML or zlib stream. It did not perform a protected export.

For the catalog, prefer automatic preparation from the authorized levels.rpf. If the provider supplies decoded files instead, request the PSIN prefix of 458752 bytes or the complete original PSO. An authorized read-only export of the seven clear streams is sufficient. No continuation or PSO checksum frame is needed when using the SHA-256-pinned prefix. It is an input to the linker and is never passed to the game as a standalone PSO.

Place the changeset export and any separately supplied catalog input in a folder under the selected GameData tree and run **Scan and prepare**. Keep the matching executable and its archives in the selected tree. Use **Advanced** to select a loose catalog input or changeset outside that tree. Matching uses sizes and hashes so provider-assigned filenames work. Studio reads only the known unencrypted streams and exposed files. It never invokes an archive tool.

Offline features include editing GLB/glTF projects, materials, component assignments and supported handling settings, validating source structure and exchanging source packages. Without a prepared index a source check cannot certify stock collisions. Native compilation, installation, startup assembly, spawning and handling measurements require the relevant verified inputs and a compatible isolated host. A successful build alone does not prove gameplay.

## Shared local format

The active resource selector lives in `GameData/profiles-v1.json` under the [current workspace](WORKSPACE.md#workspace-location), which defaults to `%LOCALAPPDATA%/VehicleForge`. The UTF-8 object has integer schema 1, active (a profile name or an empty string) and profiles (a dictionary keyed by name). Each profile has build set to 1.0.2.1, and directory, title, catalog, changeset and vise. Each path is an absolute local path or an empty string. The build field identifies the target contract. It does not certify the selected executable. Cache indexes live in GameData/reference-*.json and reconstructed data lives in `References/` inside that workspace. The legacy reference-v1.json is used until the first named configuration is saved. Neither profiles nor caches belong in Git, a source exchange or a binary distribution.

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

See [runner profiles](RUNNER_PROFILES.md) for the current host allowlist and separate historical evidence.
