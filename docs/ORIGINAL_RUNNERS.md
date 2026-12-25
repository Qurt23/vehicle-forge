# Using the original runner with installed add-ons

This experimental path runs a byte-identical copy of a supported Windows x64 program. It uses the same package library, compiler, stock catalog and handling data as existing player profiles. Keep working profiles until you have tested your new installation.

## Set up

1. Close the game and start Studio. In **Runner setup**, select the original VODKA 0.9.0 folder or the LARP More Better 0.8.1 folder with its standard `bin/larp.exe`. Leave the install lock and other original files in place. A version label alone is insufficient.
2. Choose **Check and prepare** if prompted. Review the paths and fingerprints for the private copy and six official [VISE 0.9.7](https://github.com/letilav0/VISE/releases/tag/v0.9.7) files. The first download needs about 15.3 MiB plus 33.4 MiB from Microsoft if Direct3D is missing. Studio verifies the original graphics files and the cached components. No custom runner download, source checkout, compiler or diagnostic plugin is needed for these two exact builds.
3. Select the compatible game files and authorize local processing. The game drive must support Windows hardlinks, normally on NTFS. Allow 4.5 GiB per profile for a separate startup archive on that drive and additional workspace space for the player, packages, saves, streaming copies and temporary staging. A workspace on another drive is possible. A game folder on exFAT or a guest share without hardlinks cannot use this path.
4. Choose **Compile & Install** and **Launch Game**. Check F4 after loading a save. Use the same profile when updating or uninstalling a package. A new compile is required for earlier wheel assets to gain the updated joint frames. Existing packages and editable projects are never silently rewritten.

Studio leaves the original launcher and its Play destination unchanged. Starting the original executable directly against original game files does not activate this profile. A previously configured Play link continues to select its own profile. Different profile approvals, add-on lists and saves are kept separate. Start the new profile through Studio. Keep the original program, game drive and chosen workspace connected. Do not copy approval files or put unrelated mods in the private player.

## How startup works

* [Runner inspection](../vehicle_runtime/runners.py) verifies the original host and checks the [pinned runtime inventory](../vehicle_runtime/stock_player.py). The original ABI stays at zero. Trust is scoped to the private path, program, inventory, title and VISE hashes. The support decision never adds an ABI-1 approval or an archive overlay flag.
* The [game view](../vehicle_runtime/game_environment.py) supplies the regular title path to the original runner. The title's parent folder already contains its own private `packs.rpf` before the first read. Other game files are verified links. The [supervisor](../vehicle_runtime/shared_game.py) holds read-only sharing guards during play. Never edit the linked files. The earlier overlay transport remains available to eligible adapted runners.
* [Startup preparation](../vehicle_runtime/reference_host.py) checks installed revisions, the private body and the provider manifest. [Stock VFS preparation](../vehicle_runtime/stock_vfs.py) checks the resource keys, owner set, files and handling digest. It publishes only a complete owned layer while the package lock is held. A changed foreign layer blocks launch. Removing the last package produces an empty layer.
* The ordinary [VISE VFS plugin](https://github.com/letilav0/VISE/blob/v0.9.7/plugins/vise-vfs/README.md) picks up `mods/stream/addon` at pack mount. Loose common files supply the changeset and the private handling catalog. Whole-archive overrides are disabled. The menu reads the private `addons.tsv`. An index refresh alone cannot add a model to an initialized title.
* The published [startup callback contract](https://github.com/letilav0/VISE/blob/v0.9.7/docs/vehicle-addons.md#startup-vfs-contract) still governs users of that callback. The ordinary stream route does not call it. Adapter checks remain in force for existing profiles.

## Evidence and limits

On the physical host, the original programs plus six VISE 0.9.7 files reached gameplay with multiple independent vehicles. The first four-vehicle VODKA test and three-vehicle LMB test matched 20 and 15 resource assignments, respectively, against the prepared players. A second LMB run loaded the same four configurations as VODKA with 20 registrations. F4 logged each of the four spawns and entries on both runners. Their compiled catalogs contained all 327 unchanged original records. The user confirmed play and reported wheel defects. A successful spawn is insufficient evidence of correct motion, appearance or lighting. The current wheel change is a compiler candidate until checked during slow travel in both directions.

The first VODKA attempts redirected the entire archive through VISE. Redirecting even an identical copy of the stock bytes failed during initialization. Pre-positioning the private archive avoided that failure. No runtime patch is used. Testing the exact standard binaries gives no approval for the alternate Zen executable, other versions, arbitrary third-party plugins or future VISE bundles.

The local source checker reports input suitability separately from clean Windows setup, launcher integration and gameplay. A release decision still requires those acceptance results. The existing [adapted player tests](RUNNER_PROFILES.md#private-host-evidence) remain separate.
