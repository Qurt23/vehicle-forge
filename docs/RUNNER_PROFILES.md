# Runner updates and local evaluation

Use an authorized checkout of [VODKA](https://github.com/skuza-oss/vodka), [LARP More Better](https://github.com/larp-more-better/larp-more-better) or [PascalVODKA](https://github.com/CheatoOfficial/pascalvodka). Check out
the exact release tag. The upstream executable and Cargo package name can
be identical in both families. Forge uses Git commit IDs for source and
fingerprints plus path-bound approvals for binaries.

## Select an existing installation

Existing LARP City reference profiles remain supported. Automatic creation is available for verified locally bound ABI-1 profiles, including VODKA and experimental PascalVODKA. The reference profile uses its existing separately configured host and binding.

A fresh local setup test began with the stock VODKA 0.7.2 executable and no Forge configuration. With authorized local source checkouts and an installed toolchain, Studio prepared GameData, built both native components (45 Vise Forge and two Runtime CTests passed), built the runner, requested approval in Studio, obtained and checked its runtime dependencies, and prepared the compact modded game environment. Finish and restart restored the verified profile. Kestrel compiled and installed successfully. Gameplay was not repeated for this setup-only change.

Runner setup opens at **Ready** for a configured installation. Use **Change runner** to switch. Otherwise follow the numbered steps.

1. **Select runner** — review the detected installation or select the installed runner folder. Studio looks for reviewed 64-bit executable fingerprints and local approvals. Choose among verified installations if several are found. ABI preparation takes place in step 3.
2. **Original game files** — select the original game directory, then Studio automatically prepares or reuses the verified META/XML and component catalog. Use **Retry** or **Select existing META/XML file** if required. Once resources are verified, click **Continue**.
3. **Prepare runner** — click **Prepare**. Studio reuses a compatible prepared host where available. Otherwise it obtains the supported public source checkouts and prepares the authorized title profiles, checks build tools, builds the runner and Vise Forge, and stages runtime files. Explicitly approve a new local build in the Studio dialog. If development tools are missing, Studio opens a checklist with official installer links and a Recheck tools action. Install the listed tools using their normal installers; no terminal is needed for routine preparation. The progress bar is based on six completed or reused preparation tasks, not elapsed time. The current operation and completed tasks remain visible while background work runs. Missing authorized inputs or failed compiler checks include recovery instructions. Studio then prepares the compact modded game environment after confirmation. Keep its original build directory and pairing report for repairs.
4. **Ready** — click **Finish** to save the active runner and return to Studio. When you want to test a vehicle, use **Launch Game** on the main toolbar. It runs the normal startup checks.

Completed setup can skip directly to the summary. Expand **Advanced options** for diagnostics, repairs, host updates and backup restoration.

In **Settings → Runner profiles and compatibility**, use **Rescan** or **Select runner folder**. Studio keeps the selected build target separate from the installed executable, startup ABI and game title revision. **Use detected version** explicitly adopts a verified match. A verified mismatch blocks activation. Choose the correct executable or explicitly adopt the detected version. **Save for setup only** remembers an unverified selection but cannot enable installation or launch.

### If the executable is unverified

Standard VODKA and experimental PascalVODKA can both be named `vodka.exe`. Select the build target, then browse to the original approved `evaluation-pair/vodka.exe` or reviewed `verified-pair/vodka.exe`. A Cargo output or moved copy can have identical bytes but no approval at that location. **Use verified installation** explicitly switches to the suggested checked path. Review its location before continuing. If unavailable, continue to step 3 and use **Prepare**. Studio obtains the supported source checkout and requests approval of the exact local build. Version metadata and build reports alone never authorize execution. A stock runner may continue to step 3 even when it lacks the add-on startup integration. The selected runner must pass all checks before Finish, Compile + Install or Launch Game. Manual EXE selection remains under **Advanced options → Add executable**.

Complete the game binding and click **Finish**. For unresolved cases share the selected target, version metadata, executable SHA-256, pairing status and sanitized diagnostic output. Omit private paths and game files. PascalVODKA gameplay still needs testing on compatible GTX hardware.

On the selection page, **Set active runner** can also save an incomplete configuration. This does not grant approval or bypass launch checks. Switching profiles shows each profile’s own installed vehicles. For a new host that should retain an existing session, see **Update host** below.

A clean-profile check detected VODKA 0.8.1, added 0.8.0 manually and restored the selection after restart. After cross-drive migration, **Launch Game** started 0.8.1 and the native log confirmed mounting all three geometry tiers and vehicle metadata. This check covered startup only. The gameplay evidence below comes from earlier sessions. PascalVODKA still needs validation on compatible GTX hardware.

## Build or update

Follow [the build prerequisites](BUILD.md) including Rust, MSVC, DXC,
Git, Vise Forge and the prepared local profiles. Only build trusted source.
For a first build use the full source build in BUILD.md with selector
`auto`, `--native-inputs`, `--profiles` and `--local-evaluation`.
For a subsequent build with an approved local evaluation set:

```powershell
python tools/build_runner.py auto --upstream C:\Forge\runner --vise C:\Forge\vise-forge --output C:\Forge\next --check-patch
python tools/build_runner.py auto --upstream C:\Forge\runner --vise C:\Forge\vise-forge --output C:\Forge\next --reuse-pair C:\Forge\previous\evaluation-pair --local-evaluation
```

Studio's [runner dialog](WORKSPACE.md#runner-selection) offers **Prepare** in step 3.
It prefers the selected local evaluation pair, then the active or another
verified local evaluation pair, or prompts for the source inputs. Review the build report and type the exact host hash in
the terminal. A different host always requires its own approval. For
an already approved binary use **Select runner folder**. Use **Update host**
on a bound, idle profile to switch to an approved host of the same family.
Select the previous executable again to roll back. Never move an approved
pair. A missing runtime can be repaired with the original build directory
and `--repair-runtime` as described in BUILD.md.

Updating the host preserves the profile's vehicles, saves and session cache.
Upstream validates translations and driver pipeline blobs. Its pipeline
queue includes replay and object creation, so the count is not a count of
shader recompilations. No automatic import of unrelated launcher caches.
Use separate profiles and isolated title copies for different families,
GPUs or renderer configurations. Shader replacements are build resources,
including Pascal's alternate miss variants. Keep Cargo outputs for repairs.
Allow several GiB for each fresh build plus local title and runtime storage.

## Compatibility matrix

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

A dash means unverified. Only the original 0.7.2 reference configuration
has prior end-to-end acceptance. All other builds remain experimental.
For unlisted Git revisions, run the source check first. A clean patch is
insufficient for approval. Review the loader, dependency inventory and
startup timing before admitting a revision. The Pascal fork's release
tags differ from the version string in its Cargo package.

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
remain untested. The Studio and Python regression suites passed 229 tests
with the authorized local archive input, and Studio offline verification passed.


See the [Quick Start Guide](QUICK_START.md) for screenshots and the complete setup workflow.


Managed source checkouts on filesystems without ownership metadata (such as exFAT) receive process-scoped trust for the exact validated clone. Studio records its origin and location in the local application profile, validates ordinary Git metadata before using the exception, and propagates only that repository path to its Git child processes. Git global settings are not changed. Manually supplied unowned repositories remain subject to Git ownership checks. FAT32 cannot store large native build files. The new startup archive overlay is applied by the supported runner source builder alongside ABI-1. It reads original GameData directly and redirects only packs.rpf to an independent workspace file. Existing verified legacy bindings remain supported. Other filesystems, including exFAT or a read-only share, need ordinary file access and launch-time protection; actual runtime validation is configuration-specific. VODKA 0.8.1 cross-drive startup mounting and independent Windows VM setup, compilation, installation and startup staging from a read-only VirtualBox share have passed. A subsequent physical cross-drive overlay session verified Kiri ’86 spawning, driving, exit, re-entry and all 327 original models. VM gameplay and other filesystem-specific gameplay remain untested. See [Kiri evaluation](../examples/kiri86/README.md). PascalVODKA remains experimental.

The official [VODKA v0.8.1 Windows ZIP](https://github.com/skuza-oss/vodka/releases/tag/v0.8.1) was checked against its published SHA-256 manifest. The stock executable fingerprint identifies version 0.8.1 with startup ABI 0; preparing and verifying an ABI-1 pairing is still required before installation or launch.

## Persistent Play and runner evidence

Studio normally sets the profile-local application data root for `addons.tsv`, the provider and label paths, early fragment switches, synchronous notification and private startup archive for a single child process. Stock Play starts its own executable without that setup. A visible menu entry alone cannot register a model.

For a matching VODKA installation the install confirmation offers a profile-bound Windows Play helper. It uses the launcher's existing executable setting and saves a verified copy of the old configuration under the profile's Launcher folder. A portable launcher configuration beside the selected host takes precedence. The helper uses Studio's Python environment without opening the editor. It validates the title, host, dependencies and component pairing, resolves the active package store, and stages pending additions, updates or removals using the existing transaction. It waits for the supervised process. It handles Play only. Use the original executable for maintenance commands. Changing launcher settings while installing cancels linking. No service or global environment change is required.

The [VODKA 0.9.0 release](https://github.com/skuza-oss/vodka/releases/tag/v0.9.0) uses the dedicated title-main placement callback and a revised mounted-path resolver. On Windows the original portable launcher started the approved host twice. Adding the Deviant fixture between starts triggered restaging without Studio. Kiri and Urus used Phoenix. All three spawned and were entered, with driving and exit confirmed manually. Both world checks found 327 stock and three custom vehicle hashes valid. The existing cache supplied 19,054 stored shaders. A full preload still queued many pipelines. The second test used the launcher's optional Lazy Pipelines setting. This does not change the default.

[LARP More Better 0.8.1](https://github.com/larp-more-better/larp-more-better/releases/tag/v0.8.1) retains its own audio build script and translates shaders internally. Its optional host spin and sync replacements overlap the stock lock checked by the VFS. The default run reported `published=0`. With those replacements disabled in the child process the same host reported `published=1` and complete early fragments. Windows subsequently recorded an application hang during pipeline preparation with prewarming disabled. The cache continued growing. No missing shader was confirmed. Default prewarming reached gameplay, but the menu could not dispatch commands. The script callback had been replaced by the original instructions. The LMB adapter now commits and rolls back only changed TLS bytes, preserving unrelated callbacks on shared pages. A second host retained the callback through startup. With the isolated copy of the existing saves, the world check passed for 327 stock models and three add-ons. The menu changed the clock and spawned and entered Urus, Kiri and the Deviant fixture. Controller driving was confirmed manually. W did not accelerate with the default keyboard layout. Retesting with Keyboard Driving enabled is pending. The tested Windows portable ZIP uses bin/version.json and does not ship a signed launcher manifest. Studio verifies the original launcher and version file by SHA-256, then stages an unchanged launcher copy with its graphics dependencies and a profile-bound Play helper in a dedicated folder. Only the verified helper parent is excluded from duplicate game detection. The game still uses the approved ABI-1 host, verified components and Forge startup snapshot. The original installation and CPU variants remain untouched. Manifest-pinned builds are excluded. No custom binary bypass is enabled.

The copied launcher is for Play only. Its settings and maintenance tools are separate from the stock installation. Keep the original folder available. The launcher CLI (--play) reached the game world, with active script ticks and 330 validated registrations. Spawning, entering and driving were confirmed during this launcher session. The launcher executable SHA-256 was 1ec50381afcfe71178a49cf4d50ea440fb8c2d2cc5729ed33f763c30f5afd866.

[Original VISE 0.9.7](https://github.com/letilav0/VISE/releases/tag/v0.9.7) exposes the phase-2 dispatcher, private mount, resource list, labels and add-on menu contract. The 256-row menu limit still applies. Source compatibility is insufficient for binary approval. The VODKA 0.9.0 graphical Play test also passed with a separate, explicitly approved upstream subset plus the SDK runtime. See [component details](PERSISTENT_PLAY.md). The default build still uses Vise Forge.

### Windows x64 SHA-256 evidence

| Version | Stock host | Locally evaluated host |
| --- | --- | --- |
| VODKA 0.9.0 | `815b6ab5012f08f1cb6d917ce56204da7303aa794b2c5ef74b22354ab74ecb87` | `1a0d45645bcffb4610007be22a5a5d79a42a5b0d586fbc87959fd375cb75668e` |
| LMB 0.8.1 | `b5c223483973cadf346830588501bda7d236e008aa8fbc70b55db7ea39efda3d` | `5424c1bb1a45c7b7ea549386ab345d0e7c3a252ef1acc356b33c5a997c52a347` |
| LMB 0.8.1 with TLS delta | Same generic release | `001607591f83436dbbb497c1831f48f20efdc9ea455e2f2ddeb1182777dfe581` |
| LMB 0.8.1 Zen 5 | `cde07a26fa27976267251d26699509898adb6dcdcd6ea228aff314637f8909b7` | Detection only. Preparation builds the generic host. |

Stock fingerprints identify build targets only. Each new local build requires independent approval. Graphical Play was also confirmed on the separate LMB 0.8.1 profile after reboot and a helper update. Windows reboot persistence was verified on VODKA 0.9.0 with Vise Forge as recorded in [the acceptance log](PERSISTENT_PLAY.md).
