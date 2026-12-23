# Runner selection and local compatibility

[Setup](QUICK_START.md#3-configure-the-runner) · [Play and recovery](PERSISTENT_PLAY.md) · [Developer diagnostics](BUILD.md#optional-developer-diagnostics)

## Select an existing installation

Use **Select runner folder…** in **Runner setup**. Select a dedicated, local, writable installation containing a compatible adapted executable. Close the game before connecting. The folder and previously saved profiles are the search boundary. **Change runner folder** selects a different one. Keep each installation separate. A missing drive, mismatched host, absent startup bridge or incomplete runtime blocks game operations. Work offline to continue editing.

## If the executable is unverified

Version matching is insufficient. New automatic player setup is limited to these reviewed Windows x64 executable hashes for title 1.0.2.1, startup ABI 1 and archive overlay 1.

| Profile | Adapted executable SHA-256 |
|---|---|
| vodka-0.9.0 | `1a0d45645bcffb4610007be22a5a5d79a42a5b0d586fbc87959fd375cb75668e` |
| lmb-0.8.1 | `001607591f83436dbbb497c1831f48f20efdc9ea455e2f2ddeb1182777dfe581` |

Generic stock builds lack the required early callback. Studio cannot supply an adapted executable, game files, launcher or missing graphics libraries. Choose another complete installation. A local approval is path-, host- and component-specific. Never copy it. Existing approved legacy profiles remain independent.

## Player files

For **both** hosts above, selecting the folder checks the local pairing and existing files. Confirm the exact pairing when asked. Studio reuses a complete set or verified cache, or obtains [the original VISE 0.9.7 Windows x64 bundle](https://github.com/letilav0/VISE/releases/tag/v0.9.7). The sole asset is `VISE-Runner-Bundle-0.9.7-windows-x64.zip`, 16,076,139 bytes. Its SHA-256 matches the release API and upstream checksum list.

`22a939caae53e8982e54e299b98d354dc501dd2632234c28a84c3f2228f204e8`

The cache is `%LOCALAPPDATA%\VehicleForge\VISE\<archive SHA-256>`. These are the six upstream files relative to the selected host, with matching x64 binaries and title profiles. The proxy is the exact original VISE integration build. Never copy a Windows system DLL.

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

Users maintain runners separately. Reselect any changed installation to check it. Studio does not acquire or repair runners. Previously approved seven-file developer sets may include `plugins/vehicle_runtime.asi`. A six-file player installation neither needs nor activates that module. Missing JSON snapshots or model checks are expected in player mode. A missing mandatory file or changed approved developer set still requires review.

## Compatibility matrix

**Original VISE 0.9.7** — Adapted LMB 0.8.1 had separate sessions with diagnostics (330 checks, 22 snapshots) and without (spawning confirmed, entry logged for two models). The latter does not prove driving, persistence or a particular launch route. Adapted VODKA 0.9.0 has earlier graphical Play evidence with diagnostics. Its six-file gameplay remains unverified. No new-production installation test is inferred. See [session boundaries](PERSISTENT_PLAY.md).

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

Earlier launcher tests and the LMB fixed-path limitation are recorded in [Persistent Play](PERSISTENT_PLAY.md). The first LMB host lost the script callback through overlapping writes. The later adapted host retained the callback by committing changed TLS bytes only. The separate launcher profile keeps Clean Launch off and the original installation unchanged. No current source workflow applies host patches.

### Windows x64 SHA-256 evidence

| Version | Stock host | Locally evaluated host |
| --- | --- | --- |
| VODKA 0.9.0 | `815b6ab5012f08f1cb6d917ce56204da7303aa794b2c5ef74b22354ab74ecb87` | `1a0d45645bcffb4610007be22a5a5d79a42a5b0d586fbc87959fd375cb75668e` |
| LMB 0.8.1 | `b5c223483973cadf346830588501bda7d236e008aa8fbc70b55db7ea39efda3d` | `5424c1bb1a45c7b7ea549386ab345d0e7c3a252ef1acc356b33c5a997c52a347` |
| LMB 0.8.1 with TLS delta | Same generic release | `001607591f83436dbbb497c1831f48f20efdc9ea455e2f2ddeb1182777dfe581` |
| LMB 0.8.1 Zen 5 | `cde07a26fa27976267251d26699509898adb6dcdcd6ea228aff314637f8909b7` | Detection only. |

Only the two hashes listed at the top are eligible for new player setup. Historical fork and diagnostic observations do not transfer to the six-file set.
