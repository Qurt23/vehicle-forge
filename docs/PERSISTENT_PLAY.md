# Play installed vehicles with Studio closed

For the two [verified original runners](ORIGINAL_RUNNERS.md), select a 0.9.7 profile and use **Launch Game** in Studio or the saved profile shortcut to play with add-ons. The original launcher’s **Play** button starts the ordinary installation. Both original executables stay unchanged.

**VISE 0.9.10 is for preparation only.** Both runners [crashed at game initialization](ORIGINAL_RUNNERS.md#evidence-and-limits). Studio blocks shortcut creation. This version refuses older 0.9.10 shortcuts that point to its Play script. Retire shortcuts that still point to an older Studio folder. Choose a separate 0.9.7 profile to play.

Studio and direct Play reread matching launcher settings. VODKA Auto uses the primary display and console budget. Explicit launcher arguments retain priority. Private sessions refresh the game settings file when its source changes, preserving divergent local preferences as a backup. Private LMB startup reads a separate copy of the current TOML. Resolve conflicting overrides in LMB before retrying. Do not enable Clean Launch. Launcher-specific plugin loaders and unreviewed graphics extensions are outside the verified contract.

## Private players created from an original folder

1. [Choose VISE 0.9.7](GETTING_STARTED.md#choose-a-vise-version) and provide the authorized original startup data. Prepare the game files and use **Compile & Install**.
2. Select that profile in **Runner setup** and choose **Save Play shortcut…**. Select a writable folder outside the game and runner, for example your desktop.
3. Close Studio and use **Play … - Vehicle Forge**. The name includes the runner and a profile identifier. Make a separate shortcut for each installation. It stays bound to its original target even if you switch profiles in Studio. Close one game before starting another.
4. To unlink, delete only the shortcut. If you move the source, change the interpreter, rebind the title or replace a runner, verify the profile in Studio and create another shortcut. An existing file is never silently replaced.

The link uses Windows PowerShell to create a standard Windows shortcut to the prepared Python environment and the local Play script. Keep the extracted folder and private runtime. At launch it rechecks the installation, packages and saved settings. It cannot inherit unsaved arguments or transient environment variables from a launcher that is not running. Earlier Windows shortcut creation and target checks covered both 0.9.7 profiles. An end-to-end game session from a new 0.9.7 shortcut is pending.

With a matching launcher configuration, Studio copies existing saves into a new private session once. Later saves remain independent. Studio reuses a compatible external cache when available. Data folders inside the original installation stay read-only. Keep the original installation available. An update that changes a verified executable requires a fresh compatibility check.

## Previously linked or separately adapted installations

The remaining launcher-link and callback instructions describe earlier prepared profiles only. In particular the previously linked LMB Play button uses a separate launcher copy. Do not apply those instructions to the original-runner shortcut.

1. Finish Runner Setup with your original game folder and a verified runner. Close the game and its launcher.
2. Choose **Compile & Install**. Review the destination profile and the launcher option. Keep the installation log for the Play paths.
3. Close Studio. Open the linked VODKA launcher, or the **LMB launcher (Forge profile)** printed in the log. Choose **Play**. For LMB leave Clean Launch off. For a direct start use the generated **VehicleForgePlay.exe**. Keep Studio and its Python environment installed.
4. Load a save, open F4 and select the installed add-on. After installing, updating or removing a package, start a new session. Startup preparation can take a minute. Do not start a second copy.

VODKA uses the existing executable setting. A verified backup of the previous launcher configuration stays beside the helper. To disconnect, select the stock executable in the launcher again. A bare stock runner lacks the startup bridge. Launching the prepared engine file by itself also skips package preparation.

LMB 0.8.1 selects a fixed CPU-specific filename under bin. It has no supported external Play target. Replacing the normal engine could break updates and regular play. The tested portable ZIP uses version.json. Studio stages a byte-identical launcher, required graphics libraries and a profile-bound helper in a dedicated directory. It does not duplicate GameData or replace the original binaries. Use this folder for Play only. Keep the original installation for maintenance. Packages with a signed launcher manifest are excluded. No custom-binary bypass is enabled.

## Live Play settings

The linked launcher supplies its current environment, console choice, stream and card budgets, and intro choice at each Play. The dedicated LMB launcher also supplies its own lmb.toml and progress file. Unknown host switches are rejected. Studio and standalone starts have no live launcher command and use their prepared arguments and supported settings from disk. Repeat Compile & Install with launchers closed to refresh older helpers.

Forge still owns the verified executable, game binding, startup, plug-in policy and isolated working directory. Save and cache locations follow the verified storage binding, not arbitrary environment overrides. LMB disables TTAS spin replacement, sync recompilation and title job tracing to preserve the verified startup callback. Keep Clean Launch off. Launcher maintenance commands are not proxied. The final live argument handoff was regression tested with the Windows helper separately from the earlier gameplay runs.

## Recovery

- Missing workspace or package: reconnect the drive and check **Settings > Workspace**. Restore missing files or reinstall the affected package. Use Package Manager for intentional removal. An absent package must not silently erase the last good startup snapshot.
- Changed game, runner or launcher: reopen Runner Setup, verify the selected game and executable and repeat installation review. Recompile a package if its label or resource data is inconsistent. Do not edit the manifest by hand.
- Missing saves: verify the original launcher data path before playing. Different runners can use different stores. Do not overwrite or automatically merge saves. The LMB test used a verified, isolated copy of existing saves. Compatible caches can be reused, but the driver may still prepare pipelines.

## Startup contract

The installed package catalog alone does not mount resources. External launches previously skipped the profile environment, provider and early archive selection. The helper calls the same launch_prepared path as Studio. It checks the title, approved executable and component fingerprints, installed package revisions, workspace store and staged resources. Pending changes use the existing rollback transaction. The child receives the profile catalog, labels, resource list and private startup archive. The game reads unchanged resources directly. The helper waits for the supervised process. No service or login task is needed.

## Windows native acceptance on title 1.0.2.1

Historical observations apply to those exact components. Current source bootstrap and six-file activation were not exercised in these runs.

| Entry point | Runtime | Observed result |
| --- | --- | --- |
| VODKA 0.8.1 original graphical Play | Vise Forge | Fresh three-package installation, 330 registrations, mixed donor gameplay |
| VODKA 0.9.0 original portable launcher --play | Vise Forge | Added a Deviant vehicle between launches, 330 registrations and driving |
| VODKA 0.9.0 original graphical Play after Windows restart | Vise Forge | 330 identical registrations, three add-ons spawned, entered, driven and exited with Studio closed |
| VODKA 0.9.0 original graphical Play | Upstream VISE 0.9.7 subset plus Vehicle Forge Runtime | Updated Kiri retained its hash and appeared once, 330 registrations and mixed donor gameplay |
| LMB 0.8.1 separate original launcher, graphical Play and --play | Vise Forge | 330 registrations and controller gameplay |
| VODKA 0.8.1 direct VehicleForgePlay.exe | Vise Forge | After uninstall, Urus absent, 329 registrations, Kiri and Deviant playable |
| Studio Launch Game button, VODKA 0.9.0 | Vise Forge | 330 registrations after switching back, updated Kiri and Deviant playable |

The tester confirmed spawning, entering, driving and exiting. Logs corroborated spawning and entering. Native checks matched all 327 stock hashes and the expected add-on set without duplicates. These checks cover model availability, not every stock behavior. External tests ran without the Studio editor. After a full Windows restart, the VODKA 0.9.0 portable launcher started the approved host without opening Studio or manually preparing resources. All seven recorded file hashes matched. The fresh world check matched every pre-restart result, with no duplicate IDs or failed checks. The tester confirmed all three menu entries and driving and exiting. After the same restart, the tester confirmed LMB 0.8.1 Play with the updated helper. Optional launcher capability probes now return unsupported silently. The helper update itself was not followed by another reboot. VODKA 0.8.1 was tested before restart only. These results do not validate every launcher distribution, GPU, drive or runtime combination.

## Runtime scope and local issue notes

The default provider for eligible player profiles is [original VISE 0.9.7](RUNNER_PROFILES.md#player-files). The proxy, core, menu, VFS and two profiles match the reviewed release. Its 6,829 native hash/address pairs matched the earlier map and five hook definitions were unchanged. Developer registration checks and JSON snapshots require a separate explicitly approved plugin. A player profile has no such logs.

| Adapted host with original VISE | Historical evidence | Limits |
|---|---|---|
| LMB 0.8.1 with developer plugin | Reported 330 model checks and 22 registry snapshots | A different run from the six-file test |
| LMB 0.8.1 without developer plugin | Only menu and VFS loaded as plugins. Tester confirmed spawning. Logs report spawn and entry for Urus Enhanced and Kiri ’86. | Launch method, driving, exit, reboot and a fresh install are unverified |
| VODKA 0.9.0 with developer plugin | Prior approved graphical Play session with an updated Kiri and a Deviant fixture | [New six-file gameplay](RUNNER_PROFILES.md#private-host-evidence) was tested separately through Studio |

Existing Vise Forge setups keep their separate approvals. The fork's recent VFS, handle and light changes cannot be assumed present in upstream binaries. Neither provider is interchangeable at file level.

- [#7](https://github.com/zexrox/vehicle-forge/issues/7) tracks runner identity, title build and startup capabilities. A version match alone does not authorize launch.
- [#19](https://github.com/zexrox/vehicle-forge/issues/19) tracks runtime staging. VODKA required its replacement shaders and Agility libraries. LMB translates shaders internally. Its launcher also checked local graphics dependencies.
- Offline tests cover missing packages, mismatched labels, stale snapshots, launcher settings changes, mixed components, duplicate process rejection and simulated workspace disconnection. Physical drive removal was not tested during gameplay.
