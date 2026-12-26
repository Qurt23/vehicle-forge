# Vehicle Forge Quick Start Guide

**Using an original runner?** Studio can prepare the verified [VODKA 0.9.0 or standard LMB 0.8.1 installation](ORIGINAL_RUNNERS.md) without a development environment.

**Unreleased Windows x64 preview.** [Home](../README.md) · [Requirements and recovery](GETTING_STARTED.md) · [Studio reference](WORKSPACE.md) · [Compatibility](RUNNER_PROFILES.md)

## 1. Start Studio

After publication open the [repository](https://github.com/zexrox/vehicle-forge), select **Code** → **Download ZIP** and use **Extract All**. Open the extracted `vehicle-forge-main` folder and double-click **VehicleForge.exe**. The public ZIP still contains the previous version until this update is approved.

Keep the setup window open. [Offline recovery](GETTING_STARTED.md#offline-recovery) accepts verified original downloads. It checks for compatible Python and editor libraries and downloads missing inputs. On a PC without cached files, allow about 113 MiB of downloads for the Python 3.12 route plus space for extraction. Studio opens automatically. Choose **Work offline** to try it without a game.

![The Vehicle Library with Kiri ’86 in the preview and the dashed Drop vehicle here target on the left](screens/library.png)

*The empty library offers **Explore the Kiri '86 example**. Your saved vehicles will appear here later.*

## 2. Choose storage

Keep the default workspace or choose a writable location in **Settings**. Keep the editor folder separate from projects, games and runners. Reconnect removable drives before opening existing projects. See [workspace location](WORKSPACE.md#workspace-location) for file system constraints.

Open **System** in the library if setup needs attention. **Check again** refreshes the counts. **Show details** explains failures. **Install all missing requirements** considers the core editor and explicitly selected features only. A failed check can also mean a file is locked.

![System selected in teal with nine editor checks passed and optional compiler listed separately](screens/system.png)

*On this host all nine editor checks passed. An absent optional compiler does not prevent editing.*

## 3. Configure the runner

Close the game. In **Runner setup**, choose **Select runner folder…**. Select the original LARP More Better 0.8.1 folder containing `bin` or the VODKA 0.9.0 folder containing `vodka.exe`. Use **Check and prepare** for a saved installation. Leave the installer lock in place.

In the pairing prompt, leave **VISE 0.9.10 (experimental)** unchecked to use **0.9.7** with readable startup data or a verified export. If you have neither, you can check the box on a fresh profile to try setup without an export. Review the selected version and approve that pairing. To keep an existing profile and try the other version, [open a separate profile](GETTING_STARTED.md#choose-a-vise-version). If you see **Offline editing only**, check the [compatibility table](RUNNER_PROFILES.md).

![Connect your game showing Work offline and Select runner folder](screens/connect.png)

*Studio remembers the selected installation. Use **Change runner folder** to switch.*

Studio first checks local files and the cache. If needed, it downloads the approved bundle (15.3 MiB for 0.9.7 or 17.0 MiB for 0.9.10) and verifies all six files. No compiler is required. If interrupted, check the connection and use **Retry download**. Keep existing plugins and backups intact.

## 4. Select original game files

If asked, choose **Select original game files…** and select your supported game directory.

- **0.9.7** — Choose **Use clear files only** for readable inputs. For a protected startup file, choose **Select existing META/XML file…** or **Select META/XML file…** and select your authorized `ccs_core_vehicle_nonrpf.meta`, matching XML export or provider ZIP. You can also use the [workspace export folder](RESOURCES.md#protected-startup-file). A separately configured reader has its own permission prompt.
- **0.9.10 (experimental)** — Studio checks the original `common.rpf` for build 1.0.2.1. No manual export is required. The game opens its own startup document and VISE applies Studio’s changes. In-game loading still needs validation.

## 5. Prepare and finish

Studio checks and caches the [included Windows x64 texture encoder](../compiler/prebuilt/NOTICES.md) automatically. Keep the ZIP contents together. If integrity checks fail, extract a fresh copy. A developer can also choose **Set up vehicle compiler** to build locally.

**Developer build only.** The following older prompt concerns an optional source build. Normal installation uses the included image encoder without a C++ toolchain.

![Compiler prompt with cost, Show details, Set up vehicle compiler and Continue editing](screens/build.png)

*Only the optional source build requires development tools. Review the download size and approval prompts before continuing.*

Review any destination or environment replacement prompt and finish runner setup. A verified runner alone does not mean original game files have been prepared.

## 6. Import and edit a vehicle

**GLB or glTF** — Use **Import vehicle** or drop the file on the dashed sidebar target. Keep a glTF file with its buffers and textures. A single supported model should open directly. For the included example, choose **Explore the Kiri '86 example**. Check **Overview**, **Materials**, **Components** and **Wheels & suspension**. Choose a unique internal ID and save the editable project outside the extracted source.

![Kiri ’86 in the editor with the Overview fields and Compile & Install at the top](screens/editor.png)

*The Source preview shows the model you opened. Check the wheel source and native output separately.*

**GTA V** — Drop a supported OPEN archive or folder into Studio or select **Import GTA V Vehicle**. The built-in reader works offline for supported Legacy and Enhanced files. Keep companion textures and metadata together. Extract a RAR first if Windows cannot read it.

![System showing the built-in GTA V reader](screens/reader.png)

*Check **System** if a source file is missing. [Reader and conversion details](GTA-V.md)*

**OBJ geometry prototype** — Choose **Import vehicle** or drop a UTF-8 `.obj` with triangulated faces. Supply position, UV and normal indices for every corner. The importer keeps object and group names, splits UV seams, converts the vertical UV convention and creates an editable GLB beside the new project. It leaves the original file alone. Review scale, axes, wheel anchors and the unassigned material before compiling.

Files are limited to 64 MiB, one million triangles and one million entries per attribute. OBJ material libraries, material assignments, vertex colours, curves and untriangulated polygons are outside the prototype. Studio stops on unsupported input and reports the line. Use GLB with embedded textures when the source needs materials or a hierarchy.

**Check the fit.** Start in **Source**. Choose **High**, **Medium** and **Distant** below the viewport. Compare small trim, both wheel arches and the position of each hub. Fitted views show selected source parts. A donor part appears in the game. If the fit cannot be prepared, Studio returns to Source. Check **Runner setup**, the selected donor and the wheel anchors before retrying.

## 7. Compile and install

Use **Compile & Install** in the editor with a prepared profile. Check the destination and resolve any identity conflict. On success, check **Installed vehicles** for one entry. Use **Launch Game**, load a save, press **F4** and open the vehicle spawner. Select your installed display name and the spawn or enter action. After updating or removing a package, start a fresh session. The [compatibility record](RUNNER_PROFILES.md) explains what has actually been observed.

## 8. Updates and troubleshooting

Close Studio, the game and any linked launcher. Extract the newer ZIP into a **fresh** folder. Start the new copy using step 1. Check your workspace and saved runner. Keep the old source until any linked Play target has been refreshed and verified. Do not copy approval files. If tools need rebuilding, follow step 5. If the connection drops, retry setup when online or use [offline recovery](GETTING_STARTED.md#offline-recovery).

If a package folder contains extra files, move your own files to a safe location before retrying the update or removal. After an interrupted replacement, use **Build → Restore previous vehicle** in the affected profile. A damaged startup compression entry is regenerated on demand. Leave the game’s shader and pipeline caches in place.

The images show the local preview on a prepared Windows host. Current captures of GitHub extraction, first network setup, pairing, game resources, installation, upgrades and the in-game menu are unavailable. Those steps are described in text.

## Play with Studio closed

Open **Runner setup** for the prepared profile, choose **Save Play shortcut…** and select a folder such as your desktop. Use the named shortcut for that installation. Keep the extracted program folder. The original launcher’s **Play** button starts the ordinary installation. See [Play and recovery](PERSISTENT_PLAY.md) for removal, settings and older launcher profiles.
