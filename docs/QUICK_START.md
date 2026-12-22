# Vehicle Forge Quick Start Guide

Vehicle Forge Studio creates independent GTA VI vehicle add-ons. Vise Forge is the companion runtime that registers and spawns them in the game. Studio prepares its integration during runner setup.

## 1. Start Studio

Extract the entire Developer Preview source ZIP into a dedicated folder. Install official [64-bit CPython for Windows](https://www.python.org/downloads/windows/) (stable 3.12–3.15). Double-click **Start Vehicle Forge.pyw** in the extracted folder. Choose **Download from PyPI** or **Use local packages** with a folder of matching Windows Python wheels. The launcher installs only hash-pinned dependencies into a private environment. It checks and reuses a working environment on later starts. The [Windows build guide](BUILD.md) covers the alternative PowerShell launcher.

A first native build may need Git, Rust, Visual Studio C++ Build Tools, CMake and the Windows SDK. Studio identifies missing tools and offers official installer links. Install the requested components and select **Recheck tools**. Existing verified installations are reused.

## 2. Choose storage

If the default storage location suits you, skip this step. To choose another drive first, select **Work offline** and open **Settings → Workspace**. Use a dedicated folder with enough space for native builds.

When changing an existing workspace, choose **Copy existing data** to copy and verify it, **Use without copying** for an empty workspace, or **Open existing workspace** if you already moved your files. Cancel leaves the previous selection active. Studio retains your originals and offers optional cleanup of verified obsolete copies after a successful migration. Reconnect a disconnected drive or reopen its workspace in Settings before importing or compiling.

## 3. Configure the runner

Select **Select runner folder** on first launch, or **Settings → Runner → Change runner** later. Choose the folder containing the game runner. Studio checks the executable and shows the detected version. Select an existing saved installation to switch back. Advanced options retain manual version and executable selection.

The illustrations below are from an earlier preview. Labels and the order of the automatic steps have changed.

![Runner Setup Wizard showing the detected executable](screens/quick-start-runner.png)

VODKA 0.7.2, 0.8.1 and 0.9.0 have native validation evidence. LARP More Better 0.8.1 uses a separate prepared runner. Some intermediate releases have ABI and registration evidence; PascalVODKA remains experimental. See [runner compatibility](RUNNER_PROFILES.md) for precise support. Unknown executables require verification.

## 4. Select original game files

Choose the existing directory containing your authorized compatible title build (1.0.2.1) when prompted. Confirm authorized processing. Studio detects the compatible title and required archives first, then builds or updates the local resource reader if required. It automatically verifies or prepares the required META/XML, component catalog, vehicle references and stock handling data in your workspace. Prepared resources are reused while the original files and their verified contents remain compatible. Setup continues automatically once prerequisites are complete. If preparation fails, use **Retry** or **Select existing META/XML file** to select an authorized stock export from any local folder. Studio verifies its exact stock declarations and caches it locally. You can also select a different game folder. Detailed errors and optional local diagnostic export are available through **Resource diagnostics**.

Direct protected META/XML reading requires the supported title and matching common.rpf as well as a Windows x64 CPU with AVX2. Existing authorized XML remains available as a fallback. The modded game environment copies only the mutable startup archive, packs.rpf (approximately 4.47 GiB), into your workspace. Newly prepared compatible runners read all other files directly from your original game directory, with write protection during launch. The game folder and workspace can be on different drives, including a supported read-only network or VM share. Studio shows the required space before preparation. Existing verified installations can retain their previously prepared game environment. No complete game copy is required.

![Step 2 with verified resources and manual META/XML fallback](screens/quick-start-resources.png)

## 5. Prepare and finish

Studio checks the requirements, obtains supported source files if necessary, prepares missing runtime and runner components, validates runtime dependencies and creates the compact modded environment. The percentage counts verified or reused preparation tasks. Long builds can take several minutes.

If a public source download is unavailable, choose **Choose local folder** and select an authorized Git checkout for the named dependency. Keep the hidden .git folder intact. A ZIP of just the files cannot supply the revision history. The runner must match the selected release. You can also use **Advanced options → Choose local build sources**. If you have no matching source or previously verified installation, you can continue editing offline. The graphical setup verifies the required VISE profiles directly and leaves Windows script policy unchanged.

Review the pairing information if Studio asks you to approve a new local build. Approve only the exact build you trust. Studio saves the selected profile after verification and returns to the library. Studio manages source checkouts on exFAT with exact repository-scoped Git trust after validation. If Git cannot verify a manually supplied checkout, choose an owned NTFS checkout or let Studio download new sources. FAT32 is unsuitable for writing the private archive or large build outputs. Newly prepared runners do not require hardlink support on the original game drive.

![Ready page of the Runner Setup Wizard](screens/quick-start-ready.png)

## 6. Import and edit a vehicle

Choose **Import vehicle** or drop a model, supported archive, extracted mod directory or readable DLC package onto Studio. One clear match opens directly and creates a project. Multiple vehicles require a selection. The experimental [GTA V importer](GTA-V.md) may request Git and the .NET 8 SDK to prepare its optional reader. Supply matching textures beside the model.

![Studio home screen with the Kiri ’86 example](screens/welcome.png)

Phoenix is the default donor. To choose another donor during import use **File → Import GLB / glTF** or enable import review under **Settings → General**. Deviant requires a compatible two-door fit and explicit door, hood and trunk surface selections. Studio prepares its extra resources automatically. Reopen or change the donor under Advanced / Skeleton → Review donor and panels. See the [donor guide](DEVIANT.md).

Review geometry, materials, component assignments, wheels, seat anchors and lighting. Auto Import can recognize many parts. Correct ambiguous assignments in the relevant editor and save the project. Material Preview approximates native rendering; Solid and Wireframe help inspect geometry. Move the camera with left-drag, right-drag to pan and the mouse wheel to zoom.

![Studio editor showing an editable Kiri ’86 project](screens/editor.png)

## 7. Compile and install

Close the game. Choose **Compile & Install** to validate, compile, check the package and update the selected profile. Studio asks before an unlinked replacement, an optional launcher link or a conflict. It verifies startup separately. If startup fails after a library change, use **Build → Check game startup**. **Build** also provides compilation without installation and the option to restore a verified previous package.

Use **Launch Game** to start your configured runner. Studio prepares pending startup changes and checks the runner, runtime dependencies and pairing. Once in the game, open Vise Forge with F4, choose Vehicle Menu → Vehicle Spawner, select your installed vehicle and choose Spawn and enter. Native damage, glass interaction and dynamic lighting remain incomplete; see the README for limitations.

When Studio detects a matching verified runner and original game directory in the existing VODKA launcher configuration, Launch Game uses the same save, settings and cache directories. The managed add-on provider is verified and published to its dedicated folder; original GameData stays protected. The first launch of a newly built host may still prepare pipelines because VODKA's warm-manifest identity includes the executable hash and runtime configuration. Studio does not bypass this validation. Future launches of the same host reuse compatible entries. If older Studio sessions contain different saves, back up both locations and reconcile them with the launcher's save manager before continuing. Studio never replaces newer saves with an older copy. Close VODKA before launching through Studio.

## 8. Updates and troubleshooting

Extract an updated source ZIP into a dedicated installation folder and use its launcher. Keep your Studio settings and workspace. Do not copy previously generated binaries into the new installation. Reopen Settings to confirm your workspace and runner or use the Runner Setup Wizard to prepare only missing components.

If preparation fails, use the displayed recovery action or expand technical details. **Advanced options → Diagnostics** opens runner compatibility details. The Build / Output panel exposes compiler and startup logs; export sanitized diagnostics before sharing them with contributors. Do not share private paths, project assets, keys or proprietary resources. If you cannot access your workspace, reconnect it or use **Settings → Reset Studio Configuration**; projects and game files are retained by default.

See the [workspace guide](WORKSPACE.md), [build instructions](BUILD.md), and [resource prerequisites](RESOURCES.md) for more detail.

## Play with Studio closed

Close the VODKA launcher before confirming installation. If Studio finds a matching launcher and game folder, select the optional launcher link to enable it. Open the launcher and choose **Play**. The helper checks the runner and prepares pending add-on changes before starting. Studio backs up the previous launcher configuration in the profile's Launcher folder.

If the option is missing, verify the game directory and runner version in both applications. Use **Standalone Play** at the path printed in the installation log for a prepared profile, or use Studio. For the supported LARP More Better 0.8.1 portable package, open **LMB launcher (Forge profile)** from the path printed after installation and choose **Play** with Clean Launch off. You can pin that launcher to Start. The original installation still launches the stock game. Manage saves and updates through your original installation, not the separate Play folder. Running a stock game executable directly skips add-on setup. To disconnect VODKA, select your original executable in its settings. Keep the approved runner and Studio installation available even when Studio is closed.

**LARP More Better 0.8.1 keyboard controls.** Open **F10 > Controls > Keyboard Driving** to use W for acceleration and S for braking. If needed, open **All settings** with Shift+F10. The default layout uses the left mouse button for acceleration and the right for braking.
