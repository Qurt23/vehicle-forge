# Vehicle Forge Quick Start Guide

Vehicle Forge Studio creates independent GTA VI vehicle add-ons. Vise Forge is the companion runtime that registers and spawns them in the game. Studio prepares its integration during runner setup.

## 1. Start Studio

Extract the entire Developer Preview source ZIP into a dedicated folder. Install official [64-bit CPython for Windows](https://www.python.org/downloads/windows/) (stable 3.12–3.15). Right-click **tools/Start-Studio.ps1** and choose **Run with PowerShell**. The launcher creates an isolated Python environment and installs the pinned dependencies. See the [Windows build guide](BUILD.md) if the launcher reports an issue.

A first native build may need Git, Rust, Visual Studio C++ Build Tools, CMake and the Windows SDK. Studio identifies missing tools and offers official installer links. Install the requested components and select **Recheck tools**. Existing verified installations are reused.

## 2. Choose storage

On the first setup screen select **Choose workspace**. You can also open **Settings** from the home screen and use **Workspace location → Browse → Save**. Select a dedicated local folder with free space, preferably on a large drive.

When changing an existing workspace, choose **Copy existing data** to copy and verify it, **Use without copying** for an empty workspace, or **Open existing workspace** if you already moved your files. Cancel leaves the previous selection active. Studio retains your originals and offers optional cleanup of verified obsolete copies after a successful migration. Reconnect a disconnected drive or reopen its workspace in Settings before importing or compiling.

## 3. Configure the runner

Open **Settings → Runner profiles and compatibility**. In the first step, select the folder of your existing VODKA installation. Studio finds the executable and shows the detected runner identity, executable filename, and selected version. If you have several installations, choose the intended one. Manual executable selection is available under Advanced options.

The screenshots use fictional local paths for illustration.

![Runner Setup Wizard showing the detected executable](screens/quick-start-runner.png)

VODKA 0.7.2, 0.8.1 and 0.9.0 have native validation evidence. LARP More Better 0.8.1 uses a separate prepared runner. Some intermediate releases have ABI and registration evidence; PascalVODKA remains experimental. See [runner compatibility](RUNNER_PROFILES.md) for precise support. Unknown executables require verification.

## 4. Select original game files

Choose the existing directory containing your authorized compatible title build (1.0.2.1) in Step 2. Confirm authorized processing. Studio detects the compatible title and required archives first, then builds or updates the local resource reader if required. It automatically verifies or prepares the required META/XML, component catalog, vehicle references and stock handling data in your workspace. Prepared resources are reused while the original files and their verified contents remain compatible. Wait until **Resources ready** appears, then select **Continue**. If preparation fails, use **Retry** or **Select existing META/XML file** to select an authorized stock export from any local folder. Studio verifies its exact stock declarations and caches it locally. You can also select a different game folder. Detailed errors and optional local diagnostic export are available through **Resource diagnostics**.

Direct protected META/XML reading requires the supported title and matching common.rpf as well as a Windows x64 CPU with AVX2. Existing authorized XML remains available as a fallback. The modded game environment copies only the mutable startup archive, packs.rpf (approximately 4.47 GiB), into your workspace. Newly prepared compatible runners read all other files directly from your original game directory, with write protection during launch. The game folder and workspace can be on different drives, including a supported read-only network or VM share. Studio shows the required space before preparation. Existing verified installations can retain their previously prepared game environment. No complete game copy is required.

![Step 2 with verified resources and manual META/XML fallback](screens/quick-start-resources.png)

## 5. Prepare and finish

Select **Prepare**. Studio checks the requirements, obtains supported source files if necessary, prepares Vise Forge and the runner, validates runtime dependencies and creates the compact modded environment. The percentage counts verified or reused preparation tasks. Long builds can take several minutes.

Review the pairing information if Studio asks you to approve a new local build. Approve only the exact build you trust. When Ready appears, click **Finish** to save the configuration and return to Studio. Studio manages source checkouts on exFAT with exact repository-scoped Git trust after validation. If Git cannot verify a manually supplied checkout, choose an owned NTFS checkout or let Studio download new sources. FAT32 is unsuitable for writing the private archive or large build outputs. Newly prepared runners do not require hardlink support on the original game drive.

![Ready page of the Runner Setup Wizard](screens/quick-start-ready.png)

## 6. Import and edit a vehicle

Select **GLB / glTF** on the home screen or drag an authorized model into Studio. Alternatively select **GTA V vehicle** to import supported ZIP, RAR, extracted mods or readable DLC packages. GTA V conversion is experimental and may need optional readers and shared textures. See [GTA V import](GTA-V.md).

![Studio home screen with the Kiri ’86 example](screens/welcome.png)

Choose Phoenix (default) or Deviant (experimental) in the donor dialog. Deviant requires a compatible two-door fit and explicit door, hood and trunk surface selections. Studio prepares its extra resources automatically. Reopen or change the donor under Advanced / Skeleton → Review donor and panels. See the [donor guide](DEVIANT.md).

Review geometry, materials, component assignments, wheels, seat anchors and lighting. Auto Import can recognize many parts. Correct ambiguous assignments in the relevant editor and save the project. Material Preview approximates native rendering; Solid and Wireframe help inspect geometry. Move the camera with left-drag, right-drag to pan and the mouse wheel to zoom.

![Studio editor showing an editable Kiri ’86 project](screens/editor.png)

## 7. Compile and install

Use the main toolbar **Compile + Install** action. Review prerequisite or conflict messages and correct the indicated issue. The compiler builds all three LODs, verifies package integrity and prepares the installed vehicle when required. An installed package is separate from the editable project and becomes available in a newly launched compatible game session.

Use **Launch Game** to start your configured runner. Studio prepares pending startup changes and checks the runner, runtime dependencies and pairing. Once in the game, open Vise Forge with F4, choose Vehicle Menu → Vehicle Spawner, select your installed vehicle and choose Spawn and enter. Native damage, glass interaction and dynamic lighting remain incomplete; see the README for limitations.

When Studio detects a matching verified runner and original game directory in the existing VODKA launcher configuration, Launch Game uses the same save, settings and cache directories. The managed add-on provider is verified and published to its dedicated folder; original GameData stays protected. The first launch of a newly built host may still prepare pipelines because VODKA's warm-manifest identity includes the executable hash and runtime configuration. Studio does not bypass this validation. Future launches of the same host reuse compatible entries. If older Studio sessions contain different saves, back up both locations and reconcile them with the launcher's save manager before continuing. Studio never replaces newer saves with an older copy. Close VODKA before launching through Studio.

## 8. Updates and troubleshooting

Extract an updated source ZIP into a dedicated installation folder and use its launcher. Keep your Studio settings and workspace. Do not copy previously generated binaries into the new installation. Reopen Settings to confirm your workspace and runner or use the Runner Setup Wizard to prepare only missing components.

If preparation fails, use the displayed recovery action or expand technical details. **Advanced options → Diagnostics** opens runner compatibility details. The Build / Output panel exposes compiler and startup logs; export sanitized diagnostics before sharing them with contributors. Do not share private paths, project assets, keys or proprietary resources. If you cannot access your workspace, reconnect it or use **Settings → Reset Studio Configuration**; projects and game files are retained by default.

See the [workspace guide](WORKSPACE.md), [build instructions](BUILD.md), and [resource prerequisites](RESOURCES.md) for more detail.

## Play with Studio closed

Close the VODKA launcher before confirming installation. If Studio finds a matching launcher and game folder, leave the launcher link selected. Open the launcher and choose **Play**. The helper checks the runner and prepares pending add-on changes before starting. Studio backs up the previous launcher configuration in the profile's Launcher folder.

If the option is missing, verify the game directory and runner version in both applications. Use **Standalone Play** at the path printed in the installation log for a prepared profile, or use Studio. For the supported LARP More Better 0.8.1 portable package, open **LMB launcher (Forge profile)** from the path printed after installation and choose **Play** with Clean Launch off. You can pin that launcher to Start. The original installation still launches the stock game. Manage saves and updates through your original installation, not the separate Play folder. Running a stock game executable directly skips add-on setup. To disconnect VODKA, select your original executable in its settings. Keep the approved runner and Studio installation available even when Studio is closed.

**LARP More Better 0.8.1 keyboard controls.** Open **F10 > Controls > Keyboard Driving** to use W for acceleration and S for braking. If needed, open **All settings** with Shift+F10. The default layout uses the left mouse button for acceleration and the right for braking.
