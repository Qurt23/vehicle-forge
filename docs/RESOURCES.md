# Game Data & Resources

Vehicle Forge and Vise Forge use local, authorized inputs. Neither repository supplies a game, a component catalog, an original changeset or machine-specific profiles. Selecting a folder does not grant permission to use its contents. Use a dedicated folder you control. Do not select an untrusted share.

## Vehicle Forge

Use **Local setup → Game Data & Resources** or **Settings → Game Data & Resources**. The Vehicle Forge menu also opens the manager directly. Skip setup to work offline.

1. Choose **Choose game data folder** and select the authorized directory for your build. In Settings use **Browse** or **Scan and prepare**. Studio identifies the supported executable by its hash. It never runs executables during discovery. An unambiguous selection triggers preparation automatically. Select the compatible runner on the next wizard page.
2. Keep the matching packs.rpf and levels.rpf next to the executable. Studio verifies the known archive streams, reconstructs the reference fragments and vehicle information, and prepares the component catalog prefix and stock identity index. Independent handling additionally requires the corresponding data.rpf.
3. Read the result before compiling. **Partial setup** means the stock references are available but the native startup inputs are incomplete. Offline editing still works. A partial scan leaves an existing complete selection in place. Do not treat a cache entry as proof of native registration.
4. Only use **Advanced** to resolve ambiguity, choose files available outside the scanned folder or select separate Vise Forge mappings. **Prepare from selected files** validates each supplied original and supports the same partial preparation as the folder scan. For the same title, a rescan of the saved profile revalidates and reuses an existing Advanced selection when the scan has no match for that input. **Save and activate** changes profiles without generating missing files. Keep the editor idle and close the game before switching. Removing a profile never deletes source files or installations.

### What the selected folder must expose

| Input | Origin and use | Supported preparation |
| --- | --- | --- |
| Vehicle references | Build-specific sections in levels.rpf and packs.rpf supply fragments, skeletons, wheels, shader information and the stock index. | The local stream reader checks each decoded length and hash. No prior model exports are needed. |
| Component catalog input | The first 458752 bytes contain the complete PSIN component pools and LSCH schema consumed by the linker. The remaining 122824 bytes are outside those sections. | On the supported build, Studio reads seven unencrypted zlib streams from the authorized levels.rpf. It verifies all stream hashes and the decoded prefix fingerprint. A separately supplied exact prefix or complete 581576-byte PSO also works. |
| Original vehicle changeset | The logical engine resource common:/changesets/ccs_core_vehicle_nonrpf.meta supplies the original seven declarations. The compiler appends add-on resources to that document. | Studio accepts either known original fingerprint or UTF-8 XML whose canonical SHA-256 matches the same stock document. Formatting-only exports therefore work. Changed values, declarations, or their order are rejected. |

Exposed files can be anywhere under the selected folder. Matching by exact size and SHA-256 works with arbitrary provider filenames. For a formatting-only export, use **ccs_core_vehicle_nonrpf.meta** or **ccs_core_vehicle_nonrpf.xml**, including inside a provider ZIP, or select it under **Advanced**. Studio caps these XML reads at 16 KiB, rejects DTDs and XML extensions and compares the complete parsed document to the pinned canonical SHA-256. Provider ZIPs must be ordinary unencrypted exports. Studio never extracts archive paths and never opens encrypted members. Limits are 64 MiB per ZIP, 4096 entries and a 32 MiB read budget for candidate entries per ZIP. Nested archives are unsupported. Verified inputs are cached in GameData/VerifiedInputs outside the checkout.

**Automatic local preparation.** Choose the authorized original game directory
in Step 2 of the Runner Setup Wizard. Studio first identifies the compatible
title and required archive files. It checks the locally built helper's
resource-reader capability rather than merely checking its filename. If the
helper is missing or outdated, Studio offers any missing official development
tools and builds the helper locally. Helper build files are stored under
the active workspace's `ToolBuilds` directory. No separate SixNG installation
or manual XML export is normally required.

The shared `LocalGameResources` provider reads the supported 1.0.2.1 resources
on demand: the stock META/XML from common.rpf, the verified component catalog
prefix from levels.rpf, the three donor fragment tiers and vehicle information
through the existing measured streams in levels.rpf and packs.rpf, all 327
stock identities, and the verified handling catalog from data.rpf. It uses
targeted reads and the existing SixNG TOC and decoding implementation only for
the known stock changeset. It retains the strict title, archive and decoded
resource checks. Supported access is limited to these verified resource paths. Phoenix is prepared by default. When a compatible Deviant fit is selected or compiled, Studio automatically prepares its additional verified reference tiers and vehicle information using the same provider. Existing complete donor resources can be reused.

The integrated protected reader requires Windows x64, AVX2, the matching
1.0.2.1 title executable and the exact supported common.rpf fingerprint.
An independently verified clear archive or an authorized existing META/XML
file remains available under Advanced if protected reading cannot work.
The runner version is independent of the title build. No game executable is
launched during resource preparation.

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
SixNG's separate CLI performs an archive-scoped TOC export. The integrated
Vehicle Forge helper reads only the verified changeset.

For the SixNG route, use Windows x64, the matching Xbox Series 1.0.2.1 title
executable and its original `common.rpf`. The external export requires
authorization to process the protected entries covered by the tool's
archive-wide operation. When that access is available through an authorized
setup, use SixNG's archive-scoped `toc-extract` workflow for `common` and
keep the output in a local directory outside the source checkout. When access
is limited to the required entry, obtain that entry from an authorized provider
and use **Advanced** to select the loose XML.

The expected indexed output includes
`toc_files/common/000012290.xml`, row 173 at offset `0x12290`, and has
1,590 bytes. The SDK accepted the retained SixNG output into an empty cache
and verified its SHA-256. The locally inspected CLI reports version 0.44.1.
The integrated reader reproduced the pinned original fingerprint from local GameData.
See the read-only export section below for the expected SHA-256.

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

LARP City and Vodka 0.7.2 are the two runner families. Private gameplay results and pending public build checks are listed in the [release notes](RELEASE.md).
