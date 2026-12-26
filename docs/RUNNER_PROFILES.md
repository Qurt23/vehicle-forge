# Runner selection and local compatibility

## Original runners in the source candidate

| Installation | Folder recognized | Managed add-on startup |
| --- | --- | --- |
| VODKA 0.9.0 | Yes, with or without the installer lock | [Experimental original player](ORIGINAL_RUNNERS.md) on a hardlink-capable game volume |
| LARP More Better 0.8.1 | Yes, root or bin | [Experimental original player](ORIGINAL_RUNNERS.md) for standard larp.exe. The Zen variant has separate requirements. |
| VODKA 0.8.1 | Reviewed original hash | Earlier gameplay used an adapted build |
| PascalVODKA | Version dependent | Experimental |

The default on both verified builds is a separate, byte-identical copy with [pre-staged game files](ORIGINAL_RUNNERS.md). Original VISE 0.9.7 mounts the resources. Both previously reached 331 definitions with 327 unchanged originals and 20 resource registrations. No extra player package, code patch, developer toolchain or Startup ABI-1 is required. With 0.9.7 a protected startup file needs a [verified export or provider](RESOURCES.md#protected-startup-file) for both runners. The complete setup and [Play shortcut](PERSISTENT_PLAY.md) remain subject to final acceptance.

**VISE 0.9.10 (experimental)** is an opt-in alternative for a separate fresh profile on those same two original builds. It requires the exact verified `common.rpf` for game build 1.0.2.1. The game opens its own startup document and Studio supplies handling and streaming changes through the official VISE patch mechanism. No manual META/XML export is required. The gameplay counts above apply only to 0.9.7. Native acceptance of 0.9.10 remains open.

Keep existing installations. All evidence below is scoped to the stated profiles and versions. See the [startup contracts](RUNNER_CONTRACT.md) for the developer fallback.

[Setup](QUICK_START.md#3-configure-the-runner) · [Play and recovery](PERSISTENT_PLAY.md) · [Developer diagnostics](BUILD.md#optional-developer-diagnostics)

## Select an existing installation

Close the game. In **Runner setup**, select the VODKA 0.9.0 folder with `vodka.exe` or the LARP More Better 0.8.1 folder containing `bin`. Selecting `bin` also works. Use **Check and prepare** for a saved original. Keep this folder available. A changed executable or missing drive blocks use of the old binding. Reselect the verified installation or work offline.

## Player availability

Use **Check and prepare** for an eligible original. An existing adapted profile has separate compatibility rules. Keep the previous working setup until the new pairing has been checked. [Choose the VISE version](GETTING_STARTED.md#choose-a-vise-version) and approve the exact pairing. Studio keeps existing profiles on their selected version. Game file access has its own permission. Studio checks the cache first. A complete matching Direct3D runtime can be reused across player versions. Otherwise Studio obtains the pinned Microsoft package after confirmation. A changed package, executable or inventory stops setup. Restore the matching trusted files or select a working profile. Do not copy approval files.

Both adapted packages remain local review pins without public download URLs. The original-player path uses the files in the selected installation. Neither path requires access to the VODKA source repository during normal selection.

## Private host evidence

The following sections describe earlier adapted players, optional development paths and their tests. Use the [original runner guide](ORIGINAL_RUNNERS.md) for the current default.

Both newly compiled players were tested separately through the Studio launch path on physical Windows with the six unmodified VISE 0.9.7 files. The tester confirmed spawning, entering, driving and exiting for every listed configuration. The private archive retained all 327 original vehicle records byte for byte. The runtime confirmed archive selection, completed binding and VISE mount on the startup thread.

| Player | Manual gameplay | Mounted resources | Total vehicle definitions |
| --- | --- | --- | --- |
| VODKA 0.9.0 | C63 with donor and imported wheels, Urus and Fortuner | 20 | 331 |
| LARP More Better 0.8.1 | Kiri, Urus and the Deviant test vehicle | 15 | 330 |

These tests used the executable and inventory hashes in the [offline package pins](../vehicle_runtime/player_component.py). The original launcher Play buttons were outside this test. The earlier LMB guest stopped before the startup callback. The physical build advanced past that point, but the build and platform differed, so the cause remains unconfirmed. LMB logged slow driver pipeline creation during startup. No comparative frame-time benchmark was made.

On clean Windows the public-style source ZIP opened Studio, recognized both originals and imported a GTA V Legacy model. The absence of publicly available players prevented native installation, updating, removal and switching between two playable profiles. Earlier lifecycle tests with private inputs cover other configurations.

## Local source preparation

For development only, set `VEHICLE_FORGE_DEVELOPER_BUILD=1` in the process environment before starting Studio. This opts into the source workflow when no verified player is available. Leave it unset for normal use.

For LMB, Studio verifies the [reviewed source revision](https://github.com/larp-more-better/larp-more-better/tree/82a3657af3d76bd4daaa305663344a59ff32d8b5), official VISE 0.9.7 SDK inputs and [Microsoft Direct3D 1.620.2](https://www.nuget.org/packages/Microsoft.Direct3D.D3D12/1.620.2). The VODKA upstream source is unavailable. If you already have permission to use revision `e71f45ab581e2a6e4562e3dd4413ee72a29add5b`, put its unchanged source ZIP with a single enclosing folder in `RunnerSources\vodka-0.9.0-source.zip`. Use the active workspace for this folder. Studio also checks the previous local cache. A release ZIP containing just the executable will fail this check. Reopen setup after adding the file. Otherwise choose a previously prepared installation or **Work offline**.

A source build may download Rust 1.100.0, locked Cargo dependencies and Microsoft C++ Build Tools with Windows SDK. Review the Microsoft and Windows prompts before continuing. Only the two required compiler and SDK components are selected. Allow several GiB for tools and temporary build space, plus one private startup archive per profile. No Git, .NET SDK, CodeWalker, Vise Forge or diagnostic plugin is required by these recipes.

Studio uses the selected workspace for verified inputs in `RunnerSources` and local output in `RunnerBuilds`. It keeps a separate build record in `LocalRunnerBuilds` under `%LOCALAPPDATA%\VehicleForge`. A cached build is rechecked before it is offered. Approve the exact resulting host and six upstream files separately. Cancelling leaves the active configuration intact. Verified downloads, installed tools and unapproved staged files can remain for retry. A failed fingerprint check must be investigated before proceeding. Never replace a recorded executable by hand.

Use **Launch Game**. A prepared player does not change the original launcher. The source-built session checks the private archive decision and synchronous VISE notification in the log. This is separate from checking installed vehicles in F4 and testing their behaviour in the game.

## Private local preview

Studio recognizes the stock executables by exact hash. It treats the standard and Zen variants in a verified LMB folder as one installation. It never uses an installer lock file to determine compatibility. Leave the file in place.

After confirmation Studio stages the matching offline player under `RunnerSessions/<profile>/VehicleForge/Player` in a custom workspace or `Runners/<profile>/VehicleForge/Player` in the default workspace. Moving the workspace retains the previous environment for rollback. Reconfirm the new location in Runner setup. Approvals never travel with a copy. It verifies the native executable, pinned runtime manifest, D3D12 files and required shaders before activating the six VISE files. Reusing the folder rechecks the original and the private copy. If the original is updated, the binding must still match. No build tools or runner downloads are involved. A first connection can require game resource permission, an original game path and disk space confirmation.

Start add-ons with **Launch Game** in Studio. The [private Play options](PERSISTENT_PLAY.md) keep existing launchers unchanged. New sessions use private saves, with a verified first copy when an existing launcher and game match. Later changes are independent. If the selected runner lives in a temporary directory, keep it available or extract a permanent copy before setup.

The offline player archives are private test inputs. They are excluded from source publication. The local maintenance utility `tools/prepare_local_player.py` accepts only a reviewed player with a pinned inventory. It excludes plugins, approval records, user settings and saves. Never distribute a private preview as the public source archive.

## If the executable is unverified

The following table covers the two historical prepared players for title 1.0.2.1. Newly compiled players use a separate local build record and require their own approval.

| Profile | Adapted executable SHA-256 |
|---|---|
| vodka-0.9.0 | `1a0d45645bcffb4610007be22a5a5d79a42a5b0d586fbc87959fd375cb75668e` |
| lmb-0.8.1 | `001607591f83436dbbb497c1831f48f20efdc9ea455e2f2ddeb1182777dfe581` |

The source ZIP excludes private players, launchers, VISE and game files. An approval is specific to the local path, executable and component set. Never copy it. Existing approved legacy profiles remain independent.

## Player files

The experimental original-runner mode uses [VISE 0.9.10](https://github.com/letilav0/VISE/releases/tag/v0.9.10) with [separate archive and file hashes](../vehicle_runtime/player.py). The hashes below apply to **0.9.7**.

For **both** hosts above, selecting the folder checks the local pairing and existing files. Confirm the exact pairing when asked. Studio reuses a complete set or verified cache, or obtains [the original VISE 0.9.7 Windows x64 bundle](https://github.com/letilav0/VISE/releases/tag/v0.9.7). The sole asset is `VISE-Runner-Bundle-0.9.7-windows-x64.zip`, 16,076,139 bytes. Its SHA-256 matches the release API and upstream checksum list.

`22a939caae53e8982e54e299b98d354dc501dd2632234c28a84c3f2228f204e8`

Studio separates cached bundles by archive SHA-256. These are the six upstream files relative to the selected host, with matching x64 binaries and title profiles. The proxy is the exact original VISE integration build. Never copy a Windows system DLL.

| Relative path | SHA-256 |
|---|---|
| `profiles/1.0.2.1.json` | `4716aff968e8541f5920d983673c901961a6a1db96353110e928ff70d6bdfa22` |
| `profiles/natives.1.0.2.1.json` | `2ae5631f14f1c71ba3309ec6371226841128af288c10c6068c3819b2e24e15fd` |
| `vise_core.dll` | `db3e5c593e59865d51eb7619873fc8bd6bfc9089377f1534d3e2aa052b435c0e` |
| `xinput1_4.dll` | `bd1106b3ab66c4a902d23bd49e8696b08c7a7633d85d8511d309f87137323d6d` |
| `plugins/vise-menu.asi` | `c51675c73b779aad2e5a64da1132e978f1524ee7d997ff38ef5c4fc7f0578aa5` |
| `plugins/vise-vfs.asi` | `ac7cb4a1170b564b922fe9d0ec7a910eafc1db81e2d14e47ead0b3aebebc8c3d` |

No other scripts or plugins are installed. Keep upstream license notices in the verified archive. The reviewed player pairing needs no replacement `vise.ini`. Local approval metadata under `LocalRunnerApprovals`, workspace bindings, generated session index, labels, provider and startup resources are separate from the archive. Keep a clean folder for each provider. Existing different, mixed, linked or unverified inputs stop activation. Setup stages missing files, checks the host again and activates the proxy last when absent. On normal error or cancellation it rolls back the files it created. After an interruption close the game and retry. Never force a different file over an existing component.

## Build or update

Users maintain runners separately. Reselect any changed installation to check it. Studio never replaces the installed runner. It can download supported source inputs to build a separate player. Previously approved seven-file developer sets may include `plugins/vehicle_runtime.asi`. A six-file player installation neither needs nor activates that module. Missing JSON snapshots or model checks are expected in player mode. A missing mandatory file or changed approved developer set still requires review.

## Compatibility matrix

See [original installations](#original-runners-in-the-source-candidate) for the preferred path. The historical matrix below concerns the older callback profiles.

**Source build check** — The clean Windows test started the editor from a source ZIP and built LMB 0.8.1 using public inputs after Microsoft setup and pairing confirmation. Studio prepared the private archive with an authorized original META export and installed a GTA V Legacy model. On the same VM an original VODKA 0.9.0 folder alone could not supply its source. Both builds completed on a development PC with approved inputs. The VM session log recorded the private archive selection, then the title stopped at state (1, 1, -1) before synchronous registration. These tests do not establish native gameplay or a compiler-free installation.

**Local installation check** — Both stock folders reached Ready in isolated Windows profiles using verified local player files, the six-file VISE pairing, 327 original vehicle IDs and independent startup archives. This checks setup only. The original programs and launcher settings remained unchanged.

**Original VISE 0.9.7** — Adapted LMB 0.8.1 had separate sessions with diagnostics (330 checks, 22 snapshots) and without (spawning confirmed, entry logged for two models). The latter does not prove driving, persistence or a particular launch route. Adapted VODKA 0.9.0 has earlier graphical Play evidence with diagnostics. The [new six-file test](#private-host-evidence) used a different executable and the Studio launch path. No new-production installation test is inferred. See [session boundaries](PERSISTENT_PLAY.md).

**Integrated source check.** A separate Windows library assembled seven local packages with both supported donors and verified the cached startup index. This checks preparation only. The six-file VODKA 0.9.0 profile reached the menu in an earlier run. A new play session with this candidate remains open. Linked LMB Play still requires the separate Forge launcher profile. PascalVODKA remains experimental. [Evidence boundaries](INTEGRATION.md)

**Earlier source and fork evaluations** — This table records historical work. It does not expand the two-host player policy.

All listed revisions passed the title thread layout and patch checks.
Release indicates a locked Windows x64 build. Check indicates Cargo type
checking only. Pair means staged, hash-checked and locally approved.
Only a live synchronous callback proves ABI execution.

| Family | Tag | Commit | Build | Pair | ABI event | Gameplay |
|---|---|---|---|---|---|---|
| VODKA | 0.7.2 | `eeb86aee` | Release | Yes | Yes | Validated reference |
| VODKA | 0.7.3 | `8ae22b02` | Check | — | — | Experimental |
| VODKA | 0.7.4 | `18b1fcf3` | Check | — | — | Experimental |
| VODKA | 0.7.5 | `926b76cb` | Check | — | — | Experimental |
| VODKA | 0.7.6 | `0f331e08` | Check | — | — | Experimental |
| VODKA | 0.7.7 | `6a4f304a` | Release | Yes | Yes | World and 337 models |
| VODKA | 0.8.0 | `7fc1ea06` | Release | Yes | Yes | World and 337 models |
| VODKA | 0.8.1 | `da4549a7` | Release | Yes | Yes | 337 models in earlier tests. Graphical Play with 330 models, direct helper with 329 after removal |
| VODKA | 0.9.0 | `e71f45ab` | Release | Yes | Yes | Original launcher Play after Windows restart, mixed donors, 330 models |
| LARP More Better | 0.8.1 | `82a3657a` | Release | Yes | Yes | 330 models registered, prepared host only |
| PascalVODKA | 0.7.8 | `b4422dfa` | — | — | — | Experimental |
| PascalVODKA | 0.8.0 | `9bbfb719` | — | — | — | Experimental |
| PascalVODKA | 0.8.1 | `38f857fd` | — | — | — | Experimental |
| PascalVODKA | 0.8.2 | `e4ad4355` | — | — | — | Experimental |
| PascalVODKA | 0.9.0 | `e5380a4b` | — | — | — | Experimental |
| PascalVODKA | 0.9.1 | `c556df41` | — | — | — | Experimental |
| PascalVODKA | 0.9.2 | `bfea86d1` | — | — | — | Experimental |
| PascalVODKA | 0.9.3 | `4d2b180d` | — | — | — | Experimental |
| PascalVODKA | 0.9.4 | `742e4764` | — | — | — | Experimental |
| PascalVODKA | 0.9.5 | `249288e6` | — | — | — | Experimental |
| PascalVODKA | 0.9.6 | `7115df1e` | — | — | — | Experimental |
| PascalVODKA | 0.9.7 | `2422b97c` | — | — | — | Experimental |
| PascalVODKA | 0.9.8 | `a5fa4765` | — | — | — | Experimental |
| PascalVODKA | 0.9.9 | `5cb78238` | — | — | — | Experimental |
| PascalVODKA | 0.9.10 | `4f331770` | Release | Yes | — | Experimental |

A dash means unverified. Each observation applies to its original set only. PascalVODKA release tags can differ from the executable's version string.

## Bridge contract and upstream work

The shared title-owner-v1 patch is in `tools/runner-patches/vodka-072.patch`.
The loader calls on_start on title-main before attaching DLLs or running
TLS callbacks. The current bridge records the owner and checks the title
call chain and state (2, 2, -1) before synchronous dispatch. The Vise
Forge dispatcher rejects wrong-thread and duplicate calls. Compare the
owner and callback thread IDs, require status 4 and successful native mount,
then independently check the live registry. Do not treat compilation or
the presence of a symbol as evidence of notification.

An upstream contribution could expose an optional synchronous, once-only
callback on that thread before changeset jobs with a retained module
reference. Keep title-specific matching in the adapter. No renderer
change or Pascal shader substitution is required.

## Hardware test record

On GTX 1060, 1070, 1080 and 1080 Ti, record the exact card, VRAM, driver,
OS, PascalVODKA commit, renderer settings and pairing hashes separately.
Use an isolated profile, the matching shader inventory and authorized title.
Verify owner/status and mount, all 327 originals, a GLB and a GTA V add-on,
menu entry, driving, independent handling and nighttime projection. Repeat
after restart and report missing geometry, mesh shader emulation errors,
frame times and device removals. Share sanitized logs only. No GTX 10-series
result is inferred from RTX 5080 testing.

## Local validation record

The isolated Windows run used title 1.0.2.1, Vise Forge dispatcher source
`942c635` and the same previously approved local components for each new
host. VODKA 0.7.7, 0.8.0 and both 0.8.1 launches produced identical
registration results for all 327 original models and ten add-ons. Each
reported owner-thread dispatch status 4, completed early fragments and
published the native mount. The menu reached live script ticks on all three.

On 0.8.1 the first run showed GLB vehicle entry and nighttime projection.
After switching back from the other builds, Vise Forge logged spawn and
entry for a GTA V import and the GLB Kestrel. Native frames showed movement
and projected lights. The independent handling catalog and handling fragments
loaded. This run did not measure individual handling parameters or compare
emitter angles. Existing processed resources and installed vehicles were
reused. No fresh GameData preparation or conversion is implied.

The PascalVODKA 0.9.10 executable reports 0.7.5 through --version. Its
release build and 201 runtime shader files were checked separately. Neither
Pascal gameplay nor a GTX hardware test is claimed. 0.7.7 and 0.8.0 driving
remain untested. The historical Studio and Python regression suites passed 229 tests with authorized local archive input.

## Persistent Play and runner evidence

Earlier launcher tests and the LMB fixed-path limitation are recorded in [Persistent Play](PERSISTENT_PLAY.md). The first LMB host lost the script callback through overlapping writes. The later adapted host retained the callback by committing changed TLS bytes only. The separate launcher profile keeps Clean Launch off and the original installation unchanged. The local build recipe applies reviewed changes only to temporary verified source files. It leaves the installed executable untouched.

### Windows x64 SHA-256 evidence

| Version | Stock host | Locally evaluated host |
| --- | --- | --- |
| VODKA 0.9.0 | `815b6ab5012f08f1cb6d917ce56204da7303aa794b2c5ef74b22354ab74ecb87` | `1a0d45645bcffb4610007be22a5a5d79a42a5b0d586fbc87959fd375cb75668e` |
| LMB 0.8.1 | `b5c223483973cadf346830588501bda7d236e008aa8fbc70b55db7ea39efda3d` | `5424c1bb1a45c7b7ea549386ab345d0e7c3a252ef1acc356b33c5a997c52a347` |
| LMB 0.8.1 with TLS delta | Same generic release | `001607591f83436dbbb497c1831f48f20efdc9ea455e2f2ddeb1182777dfe581` |
| LMB 0.8.1 Zen 5 | `cde07a26fa27976267251d26699509898adb6dcdcd6ea228aff314637f8909b7` | Detection only. |

Only the two hashes listed at the top are eligible for new player setup. Historical fork and diagnostic observations do not transfer to the six-file set.
