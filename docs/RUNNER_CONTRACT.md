# Runner contract and source ZIP acceptance

**Experimental source update.** The two tested original programs lack the synchronous startup callback. [Pre-staged game files and ordinary VISE streaming](ORIGINAL_RUNNERS.md) provide a separate path for those exact programs. Keep the installer lock intact. The following adapter requirements apply to the existing ABI-1 path.

## Responsibilities

| Owner | Required behaviour | Evidence |
| --- | --- | --- |
| Studio and VehicleForgePlay | Resolve the chosen executable by SHA-256, validate its dependencies and path-specific pairing, check the title and package revisions, prepare the session before Play. | [Discovery](../vehicle_runtime/runner_selection.py), [verification](../vehicle_runtime/runners.py), [Play](../vehicle_runtime/launcher_link.py) |
| Vehicle Forge | Retain the original 327 definitions and add private entries. Build the isolated startup record, per-profile resource list, labels and add-on index. Refresh stale packages before the title starts. | [Compilation](../vehicle_runtime/startup.py), [session](../vehicle_runtime/reference_host.py) |
| Runner | Own the synchronous startup boundary on the title thread. Supply the original title with the selected private startup archive before its first open. | [Runner changes](../tools/runner-patches), [game environment](../vehicle_runtime/game_environment.py) |
| VISE | Consume startup data, register unique native resources, read the menu index and request spawns. | [Upstream 0.9.7](https://github.com/letilav0/VISE/releases/tag/v0.9.7), [startup contract](https://github.com/letilav0/VISE/blob/v0.9.7/docs/vehicle-addons.md#startup-vfs-contract) |

## Interface for runner authors

The current ABI-1 path invokes `vise_core_notify_phase2_v1` once from the owning title thread after creation at state (2, 2, -1) and before startup jobs are built. A refused notification must stay refused. The upstream VFS v1 interface has its own lifecycle. Where used, query the loaded module via `vise_vfs_query_startup_v1`, validate size and version, and call `filesystem_ready` after device creation while readers are still held. A notification alone cannot stand in for that barrier. Ordinary plugin initialization, ticking, a timer, or a refreshed menu cannot guarantee this timing.

Treat archive selection as a separate capability. The compact environment needs exactly one private `packs.rpf` per bound profile. The reviewed overlay resolves only the root `G:/packs.rpf` read through `VEHICLE_FORGE_STARTUP_ARCHIVE`. Check the authorized title, destination, file identity, length and ownership. All other reads continue to use original resources. An ABI-1 host without this capability still needs its compatible legacy game view. The compact path has no required links and works across volumes.

The original launch paths in `apps/larp/src/run.rs` start the title without this notification. Neither reviewed original maps the private archive. The VODKA and LMB adapter patches also preserve changes made during thread initialization when restoring TLS. LMB's incompatible spin and synchronization replacements stay disabled on the verified startup path. The runtime manifest binds the exact host revision to required D3D12 and shader files. VODKA's prepared shader inventory differs from the original. Copying just an executable or a settings file is insufficient.

The smallest upstream change is a documented pre-reader callback plus a scoped archive mapping option in each normal runner. A supported loader that grants those two operations could also host a small adapter. Vehicle Forge could then pin the reviewed build, declare both capabilities and test its execution path. No replacement launcher or diagnostic plugin is necessary to implement that contract. An external helper alone cannot implement an event that the selected runner never exposes. Unreviewed versions fail closed. No process patching, signature exceptions or rewriting stock files.

## Source preparation and trust

[Studio](../studio/runner_setup.py) checks the selected original against a reviewed executable fingerprint. Existing compatible players keep their approval requirements. [Package selection](../vehicle_runtime/player_component.py) checks the recipe, package size and SHA-256, exact inventory, host and manifest digests, x64 executable, startup markers and per-shader digests. No URL or trust decision comes from the chosen installation or downloaded archive. A public entry requires the reviewed HTTPS download and corresponding-source locations plus notices. The current pins are offline only.

The [developer build](../vehicle_runtime/source_player.py) is opt-in. The recipe checks canonical input trees, applies the [reviewed source integration](../tools/runner_adapter.py) and checks the resulting trees again. It verifies VISE headers and the Microsoft runtime, uses locked Rust dependencies offline first and checks the x64 output, startup markers, shader inventory and Direct3D files. See [availability and cache paths](RUNNER_PROFILES.md#local-source-preparation).

A build record binds the output digest and runtime manifest to the recipe. A record is local evidence only. The user must approve the exact installed host and official component inventory before use. Changes to the original, profile location, prepared host or component files require rechecking. A build or approval failure leaves the existing selection in place. Reuse never grants a different installation approval.

The session log must show actual private archive selection, synchronous notification on the owner thread, completed fragment registration and publication of the expected mount. Compare every expected resource in the active session against its matching binding. Verify F4 availability, spawning and handling separately in gameplay.

## Preparing a local review candidate

Use `python tools/build_player_component.py <target> <empty-private-folder>` only with a verified local development build. Keep outputs outside the source checkout. The tool builds an allowlisted archive and reopens it for verification. The command never updates trust pins, a profile or an approval. Review deterministic output digests and revision provenance independently. For a distribution review, `--notices <directory>` includes COPYING.txt, THIRD-PARTY.txt and SOURCE.txt. Confirm the contents, modifications and dates, exact corresponding source with build scripts, licensing of dependencies and shaders, and absence of private paths or assets before proposing any public pin. Local packaging grants no distribution permission.

Both executables contain the synchronous startup bridge and archive resolver. A standalone setup process, launcher setting or later VISE plugin cannot supply those calls. The package carries only the player, manifest, required replacement shaders and optional reviewed notices. Direct3D is resolved separately from verified local runtime files or the [original Microsoft package](https://www.nuget.org/packages/Microsoft.Direct3D.D3D12/1.620.2). No first-party launcher, Microsoft runtime, VISE payload, approvals, game resources, saves or caches belong in a player archive. Private build caches and earlier local player formats remain separate.

## Components and distribution

The ordinary VISE set contains `profiles/1.0.2.1.json`, `profiles/natives.1.0.2.1.json`, `vise_core.dll`, `xinput1_4.dll`, `plugins/vise-menu.asi` and `plugins/vise-vfs.asi`. Reuse exact verified files in a private setup. Otherwise use the [pinned upstream archive and hashes](../vehicle_runtime/player.py) after consent. The ZIP is 16,076,139 bytes. Keep the separate diagnostic pairing, including `vehicle_runtime.asi`, out of the six-file path. Do not mix the Vise Forge and upstream inventories. Assembly of a six-file profile still requires an eligible host.

The [source archive check](../tools/check_bundle.py) accepts only the [reviewed Windows entry point](WINDOWS_ENTRY.md) and image encoder as programs, with matching sources and encoder notices. No offline players, VISE ZIP, approvals, game resources, toolchain or generated caches are distribution inputs. The developer-only private players include reviewed replacement hosts and runtime inventories. They cannot establish public availability. Both runner source trees carry GPLv3 terms. Any proposed binary distribution requires a separate corresponding-source and notices review under [GPLv3 section 6](https://www.gnu.org/licenses/gpl-3.0.en.html#section6), plus assessment of each runtime and shader dependency. No third-party player redistribution is proposed.

## Developer acceptance and issue notes

Run `python tools/check_runner_readiness.py vehicle-forge-main.zip <vodka-directory> <lmb-directory>` from the exact candidate. This read-only preflight compares the archived runtime policy with the checkout and assesses the supplied originals independent of AppData. Exit 2 means missing startup features. A passing preflight still requires clean Windows GUI acceptance, both host gameplay tests, 327 original definitions, revision and removal checks, runner switching, restarts and offline replay.

Track the original setup follow-up in #38. Issues #7 and #19 document earlier fixes. The [adapted player results](RUNNER_PROFILES.md#private-host-evidence) and [original player trials](ORIGINAL_RUNNERS.md#evidence-and-limits) have independent acceptance records. Neither adapted player has a public package. Source checks cannot establish gameplay.
