# Vehicle Forge Studio guide

The screenshots come from the synthetic example running in the editor. They depict the source viewport and local diagnostics. No gameplay capture is included.

![Studio welcome with the Kiri ’86 example](screens/welcome.png)

## Vehicle library

An empty library offers an interactive Kiri ’86 example. Choose **Open project** for existing work, **Create new vehicle** for guided model setup or either dedicated import button. **File > Welcome** returns to the library. **Resume editing** takes you back to your current project.

Search by name, ID or source. Filter for recent projects, installed vehicles, GLB/glTF, GTA V or compiled packages. Sort by modification time, name or source. Saved projects can have a local thumbnail. Older conversions may show GTA V without an edition.

- **Project** identifies editable source. **Compiled** and **Installed** match a local build or the active runner's package by model ID. The badge cannot tell whether edits made since the last build have been compiled.
- Select an editable row to open or recompile it. For an installed package without source, locate the original project to edit it. **Show files** opens the installed folder when present.
- **Installed vehicles** filters the library for the selected runner. The list includes pending removals until startup is rebuilt.

### Studio application data

Studio uses `%LOCALAPPDATA%\VehicleForge` for local application data, including the Qt shader cache in `cache\qtshadercache-*`. On startup, Studio moves recognized shader cache directories or nonconflicting cache files from the former `%LOCALAPPDATA%\Vehicle Forge\cache` location. Existing destination files, linked folders, locked files and unrelated data are retained. Empty legacy directories are removed when possible. Qt may regenerate missing cache entries as needed. Shader caching stays enabled, and existing Studio settings and configured project library locations continue to work.

### Recover settings or a missing workspace

Moving files in Explorer does not change Studio's saved paths. If you moved the entire workspace back to `%LOCALAPPDATA%\VehicleForge`, choose **Settings → Workspace → Reset to Default → Save → Open existing workspace**. Studio checks for a returned installation folder and repairs managed project sources and resource paths when it finds the corresponding local files. Keep the hidden installation folders inside Builds. Do not mix multiple workspaces in one folder.

For a fresh configuration, choose **Settings → Reset Studio Configuration**. This works even when the previous drive is missing. Select a managed folder to inspect its location or open it. Review the file list before **Reset and reopen setup**.

- Preferences, recent files and panel layout reset. **Restore default workspace and library locations** also clears saved external workspace choices and legacy project and package locations. External workspaces stay intact and can be reopened later.
- **Reset runner selection and remove local game bindings** is optional. Close runners first. Studio preserves the runner installations, approved fingerprints, projects, packages, prepared resources and original game files. Prepare or select the modded game environment before launching.
- Optional cleanup permanently removes only the listed generated Qt shader files and temporary Studio job files. It does not recursively delete folders or touch runner pipeline caches. Locked or changed files are skipped.
- Settings backups are private and stored under `%LOCALAPPDATA%\VehicleForge\ResetBackups`. Changed project and reference metadata is backed up beside the originals. Do not share backups. Reopen projects from the library after recovery.

### Workspace location

Go to **Settings → Workspace**. Type a full local folder path or use **Browse…**. Close the game and finish other Studio jobs before switching. Click **Save** to see the actions available for that folder. **Cancel** leaves the current settings and files unchanged.

- **Use without copying** initializes an empty or missing folder, including nested directories. Prepare resources before building there.
- **Copy existing data** copies and verifies the managed files and installed packages before switching. Studio checks free space before copying. Originals remain intact. If interrupted, the previous selection remains active. Leave the incomplete folder untouched and retry in another empty folder.
- **Open existing workspace** selects a previously used folder or a manually moved workspace root containing **Projects** and **Builds**. Keep the hidden installation directories inside Builds. Studio reuses files in place and backs up changed path metadata beside the originals. Do not select the Projects subfolder. Two copies of the same workspace with the same installation ID cannot both be active profiles. For a separate copy use **Copy existing data** with an empty folder.
- Studio stores the selection in `%LOCALAPPDATA%\VehicleForge\workspace-v1.json`, outside the installation. Keep this file when updating or reinstalling. **Reset to Default** explicitly selects the AppData workspace with its original library and package settings. Switching does not merge or synchronize files.
- Open projects retain their current paths. Reopen migrated projects from the library before editing. External GLB, glTF and game inputs stay where they were. Keep them accessible. Recent files can include external projects.
- If the drive disconnects, reconnect it or explicitly select another saved workspace. Studio never substitutes an empty default for missing storage. **Launch Game** restages changed package sets before launching. Switching does not compile vehicles.

| Folder | Contents |
| --- | --- |
| `Projects` | Saved projects, imported source packages and GTA V conversions |
| `Builds` | Build output, intermediate files and separate installed sets under `.vf-installed-<id>` |
| `GameData`, `References`, `Compression` | Local resource profiles, prepared inputs, reference data and startup compression cache |
| `Jobs`, `Logs`, `error.log` | Job files, build and Studio session diagnostics |
| `Thumbnails`, `Recovery`, `restore-*` | Previews, autosaves and startup rollback copies |
| `RunnerSources`, `ToolBuilds` | Managed source checkouts and local helper build output. New preparation uses the active workspace. Existing source and tool build folders remain available at their former paths during a workspace copy. |
| `RunnerBuilds` | New local runner builds. Existing runner builds, game bindings and approvals stay at their registered paths during a workspace copy. If you manually move a runner executable too, select it again and verify the new path. Path-bound approvals cannot be transferred. |

Some folders appear only after first use. Legacy installs keep their existing layout until copied. Keep the workspace private. Generated files may contain game resources or local paths.

### Package status and install review

**Installed** is the local library. **Staged** is the provider snapshot prepared for startup. **Active session** means that a Studio-launched process with the recorded creation time is still running with that snapshot. It does not prove native registration, spawning or driving. Externally started sessions have no Studio launch record. Use **Refresh session status** after closing a runner.

**Launch Game** is available beside **Compile + Install** and on the welcome screen. It launches the selected compatible profile using the existing ABI and component checks. If startup revisions differ, Studio stages the installed package set first. An existing runner process blocks a duplicate launch. Unsaved source edits stay open and require confirmation before launching the installed set. No vehicle compilation is performed by Launch Game.

Close the runner before changing packages. Pending install, update and removal compare installed manifests against the staged snapshot, including resource hashes. Rebuild startup and restart to apply changes. Older snapshots without revisions require one rebuild for exact comparison.

**Compile + install** and cross-profile installation both present package preflight. Read the selected profile, version, warnings and blockers before confirming. Reusing an installed ID means replacing that vehicle. Cancel and change the project ID before compiling if both vehicles should coexist. Restore a complete package for missing files, repair mismatched runner components and regenerate the stock index through Game Data & Resources when indicated. Compiling can create local build output. Reviewing or declining an installation does not publish to the library or stage startup.

## Open, import and inspect

Drop one local file or an extracted mod directory onto Studio. Projects and source packages open directly. GLB/glTF drops start import diagnostics. ZIP, RAR, readable RPF and mod directories use the [experimental GTA V reader](GTA-V.md). Select the vehicle and edition, then check the conversion messages. **File > Import GLB / glTF** opens a model directly without the optional reader.

Open examples/kiri86/kiri86.vehicle or select the sample during Local setup. To author a new vehicle, start with Auto Import Vehicle. Use glTF 2.0 surfaces with valid position accessors. For external glTF keep the single buffer and supported textures beneath the model file's directory. Local relative URIs can use spaces encoded as %20 and dot segments that stay inside that directory. Move or re-export dependencies into the model directory if they are outside it or reachable only via a symlink or junction. Export uncompressed triangles when the source depends on unavailable extensions. Retain the source separately before repair.

Drag in the viewport to orbit, scroll to zoom and use **Reset** to recover framing. Use the hierarchy to isolate body parts. Check forward direction using wheel labels and the measured axles. An automatic correction requires sufficient evidence. If labels disagree, assign corners and review the result. Inspect the dimensions in source units before interpreting physical size.

![Kiri ’86 editor](screens/editor.png)

## Viewport modes

Use the selector below the viewport. Changes here affect the preview only.

| Mode | What to inspect |
| --- | --- |
| Material Preview (default) | Base color, UVs, normal maps, metallic and roughness channels, alpha and emission. Toggle **Emission** to compare surfaces. |
| Solid | Neutral gray geometry, silhouette and shading continuity. |
| Wireframe | Triangle edges and mesh density. The anchor editor also offers X-ray. |

The editor uses studio reflections and a soft contact shadow. It approximates native rendering and cannot predict every in-game shader or dynamic lamp response. Fitted LOD views are estimates. Check all three compiled tiers in the target environment.

PNG and JPEG maps use the source UV assignments. The preview limits each image to 4096 pixels per side or the GPU limit, whichever is smaller, and budgets 512 MiB for preview textures. Missing maps, unsupported KTX2 images or unusable UVs can leave only material factors visible. Open **Texture log** for details. Changes to watched external images reload locally. Reimport to replace embedded images or recover missing GTA V shared maps.

Drag panel dividers to resize navigation, hierarchy, properties and output. **F11** toggles the side panels, **Ctrl+J** toggles output and **View > Restore layout** resets the panel layout.

### Source input and texture budgets

Studio reads geometry into memory and assembles three native LODs. A GLB, glTF document or external geometry buffer can be up to 1 GiB per file. The loader also caps a scene at 100,000 nodes, 200,000 accessors and 10 million rows per accessor because accessors expand into in-memory values. Simplify the geometry or split unusually large accessors in your modeling tool if you reach these bounds.

An encoded texture can be up to 272 MiB. This allows near-uncompressed 8K RGBA textures with container overhead. The decoded budget stays at 64 Mi pixels per image with neither dimension above 16,384. Resize larger textures or use separate maps for distinct surfaces. The source-exchange package keeps its separate 1 GiB total and 4,096-file limits. These are input safeguards. Native LOD and resource validation still applies independently.

## Inspect import diagnostics and geometry

Use Import diagnostics to review severity and confidence. Repair only understood findings. Compatibility Mode prioritizes a compatible native hierarchy. It cannot supply missing source geometry or prove that a new skeleton works. Return to the original project to compare changes. Blocking findings prevent compilation. In **Geometry**, isolate selected meshes and check scale and orientation. Check all three native tiers in LODs, including visible transitions in an authorized session.

## Materials and components

Choose Materials and inspect assignments for paint, reflective accents, glass, rubber, interior and lights. Check the underlying texture and UVs before overriding a classification. The source viewport approximates shading. Validate final reflections and night lighting separately.

For breakable glass on the Phoenix template, assign the glass material to separate panes. A single mesh can contain several disconnected panes. Forge compares fitted glass surfaces to the front, rear and two front door window positions at each detail level. It keeps the donor shatter maps for matching panes. This is an approximate fit and needs in-game validation.

If a window has no unique match, the build warns and keeps the visible geometry without a breakable window link for that pane. Rebuild older packages from source if preflight reports an invalid glass section or joint.

![Materials](screens/materials.png)

Open Components to check inherited parts and dependencies. Keep a compatible primary skeleton and inspect wheel, brake and seat anchors relative to the body. Removing a visible part can remove a required association. Use Wheels & Suspension, Advanced / Skeleton and Seats & Occupants for inspection. Enable **Show Occupants** for driver and passenger guides scaled to the vehicle. They follow anchor movement and rotation through the body. A missing anchor is indicated separately. Enable **Compile native occupant anchors** to transfer edited front seat and steering targets into supported native donor skeletons. **Detect steering target** uses identifiable steering geometry; ambiguous wheels can be positioned manually. **Read native pose** uses the optional local observer and an exact matching installed build to show actual captured joints in orange, the observed steering center in green and edit targets in blue. Studio defaults to a recorded native driving pose and automatically loads matching local captures when opening Seats & Occupants. Stationary and latest samples are selectable. When either front occupant has no live capture, Studio can use a locally prepared native reference animation for the selected layout, including the driver steering reference and finger joints. Its orange skeleton follows the editable seat anchor and actual compiler fit while keeping the authentic animation heading. Reference body proportions use the native default outfit scale when the generated cache includes it; refresh older caches with the local preparation helper. Native seat/steering mover adjustments and animation/IK can still change runtime placement. Select **Offline fixed-grip animation** to scrub the locally prepared native steering sequence using the phase slider; its samples are animation references. The angle-to-phase calculation was validated against sampled runtime graph inputs; the complete input selection, blending and IK are still unverified. The optional **Steering plane normal** sets a source-space plane direction; leave it empty for automatic orientation. Unsupported or unprepared layouts retain an estimated guide and are identified in the status. See [offline passenger preparation](../research/OCCUPANT_POSITIONING.md#offline-passenger-reference-animations). Moving or rotating a seat moves its single orange skeleton; edited native poses are previews until recompiled and measured again. If no capture is available, seat anchors remain editable; simplified skeletons can be explicitly selected through **Estimated editing guides**. The observer can retain separate driver and passenger samples and display measured finger joints when available. Front passenger XYZ translation has been measured on two donor layouts. A uniquely recognized, separately modeled steering wheel can bind to the native steering joint when native occupant anchors are enabled. Seat yaw is preview-only: experimental leaf and mover rotations did not change animated passenger heading. Native steering joint rotation was observed in gameplay, and steering bindings were structurally verified across all three LODs. Exact animated hand contact and broader visual validation remain open. See [occupant positioning research](../research/OCCUPANT_POSITIONING.md).

In **Lighting**, use **Emissive surfaces** for visible materials and **Light emitters** for native anchors. Select a marker or list entry, drag an axis or plane, or edit XYZ. Headlamps also support yaw and pitch. Mirror edits only when both sides should change. Use undo, redo or reset to automatic before saving and recompiling. See [native results and limits](LIGHTING.md#native-results-and-limits) for shared beam origins and unverified controls.

![Components](screens/components.png)

## Identity and handling

Use Overview to set manufacturer, display name, model, optional year, author, license and version. The internal ID controls model identity. Use a unique lowercase identifier. A descriptive class label does not change physics. Save a duplicate before changing identity. A native collision check requires the prepared stock index.

Enable independent handling only for a compatible template. The following raw ranges are the current compiler guards in compiler/handling_catalog.py. The center column is the template reference. These are not universal physical limits.

| Raw field | Reference | Allowed range |
| --- | ---: | ---: |
| fMass | 1660 | 1200–2100 |
| fBrakeForce | 0.375 | 0.1875–0.75 |
| fSteeringLock | 0.725 | 0.35–0.725 |
| fEngineInertia | 0.165 | 0.165–1 |
| fSuspensionRaise | 0.02 | 0–0.05 |

Engine inertia is not a top-speed setting. Do not infer units from the labels. Compare one parameter at a time using a repeated route, initial speed, braking point and vehicle state. Retain a baseline run, record motion and check the unchanged template.

![Handling controls](screens/handling.png)

## Build and install

Use **Tools > Validate project** for offline checks. Under **Build & Install**, select **Check build prerequisites** to check local references, the encoder and the current project. Review the separate runner compatibility summary before installation. Expand output for diagnostics, stage progress and logs. Compile produces a local build. Compile and install also needs complete startup inputs. Keep the runner stopped during library changes. After an update or removal, rebuild startup and verify the resulting list in a fresh session. Restore the backed-up profile if any component fails to validate.

![Source validation](screens/diagnostics.png)

### Runner selection

After selecting a runner and original game files, click **Prepare** in step 3. Studio installs missing integration components and shows the additional storage requirement before preparing the modded game environment. New supported runner builds redirect the early startup request for `packs.rpf` to a separate verified copy under the workspace's `GameEnvironments` directory. All other game files are read directly from the original directory. This works independently of whether the source and workspace share a drive or support hardlinks. The workspace must support a file of approximately 4.47 GiB.

The native startup archive is opened before the Vise Forge in-game VFS is active. The runner's automated source preparation therefore applies a small early filesystem adapter extension alongside ABI-1. Only the exact package-root `packs.rpf` request is redirected. Studio verifies the exact pairing, checks the private archive, and holds read-only protection of original files through the runner's lifetime. If a filesystem cannot supply the necessary protection at launch, Studio reports the failure and leaves the original files unchanged.

Existing verified bindings and cached resources remain usable. A compatible legacy hardlinked environment can still be opened; use **Use compact game view** with a newly prepared overlay-capable host to switch while retaining the old binding and its existing runner session. Studio never duplicates all GameData. For an existing isolated installation use **Advanced options → Use existing isolated game**.

A failed preparation leaves the previous binding active. A complete unbound private archive can be verified and reused on retry. Interrupted setup may leave a temporary directory. Click **Finish** to return to Studio and **Launch Game** when ready to test.

After workspace migration, Studio offers optional removal of byte-identical verified copies of managed files from the previous workspace, reporting the exact paths and storage recovery. Changed files, unrelated data, original game files, existing runner installations and sessions are retained. The default action keeps the originals. No cleanup occurs before activation succeeds.

The VODKA 0.8.1 overlay build was compiled and locally paired. Cross-drive physical preparation copied exactly 4,798,213,264 bytes; Kestrel compiled, installed and mounted on the title thread. Repeated preparation required zero archive bytes and startup regeneration verified the same snapshot. In a separate Windows VM, Studio used a read-only VirtualBox share without hardlinks, built the runner and components from public sources, reached Finish, compiled and installed Kestrel, verified the startup snapshot and retained the configuration on restart after a ZIP update. Game launch in the VM was not tested. Physical driving and stock-model checks were deferred during that setup test. A subsequent Kiri ’86 session on the same VODKA 0.8.1 overlay build verified spawning, driving, exit, re-entry and all 327 original models. See [the Kiri evaluation](../examples/kiri86/README.md) for the unresolved isolated access violation and remaining test limits.

1. Open **Settings → Runner profiles and compatibility**. Studio checks the configured VODKA launcher, local VODKA and PascalVODKA version folders, managed builds and existing profiles. Use **Rescan** after installing a build, or **Select runner folder** for an installation elsewhere.
2. Select **Runner version** to find a matching profile. The validation level describes evidence for the release. **Installed profile** identifies the concrete executable and its own checks. Choosing a target does not approve any binary. When the version is inconclusive, Studio suggests the newest listed standard VODKA target. File version and build report hints remain unverified.
   A manual target stays selected when browsing or changing executables. If a verified executable belongs to a different release or family, **Use detected version** adopts its target. **Save for setup only** remembers unverified builds. A verified mismatch blocks activation. For a raw build or moved copy, [select the approved staged installation](RUNNER_PROFILES.md#if-the-executable-is-unverified). The game title build is checked separately.
3. Click **Prepare**. Studio checks local prerequisites, reuses approved builds, or obtains the supported public runner and Vise Forge sources. For a first build, authorize the official VISE source inputs. If tools or inputs are missing, Studio gives recovery instructions. Review the completed build in Studio and explicitly approve the exact local pairing. The setup continues to the compact game environment. For an offline setup, **Advanced options → Choose local build sources** allows existing authorized checkouts. No terminal commands are needed for routine preparation.
4. Use **Update host** on the existing bound profile to keep its installed packages and session for a compatible same-family update. For a separate installation use **Select runner folder** and **Prepare Game Environment**. Separate profiles have independent installed sets. Switching does not move projects, change the library location or copy packages.
5. On **Ready**, click **Finish** to save and return to Studio without starting the game. Both **Compile + Install** and **Launch Game** use this saved choice. Without a saved selection or existing reference configuration, Studio prefers the newest ready standard VODKA release, then a complete pair needing a game binding. Experimental PascalVODKA requires manual selection.

See the [version matrix and update procedure](RUNNER_PROFILES.md). Studio shows the detected runner and version, title build, startup ABI, exact component pairing, runtime dependency availability and overall native add-on readiness separately. Follow the recovery instructions for each blocked check. Unknown hosts and recognized ABI-0 hosts cannot start native add-ons; use the supported ABI-1 build and pairing workflow in [BUILD.md](BUILD.md). Use Install / repair Vise Forge for a mismatched component set and the documented --repair-runtime command for missing Vodka runtime files. An unconfigured runner is expected offline. Passing runner preflight does not establish native gameplay or package registration.



## Save diagnostics and choose what to share

**Import diagnostics → Save detailed diagnostics locally** writes the full import report to a new JSON file. It may contain local paths, model or material names, and detailed findings. Review it before sharing. **Sanitized support report** previews a separate summary for issue reports. Studio does not send either report.

Use Vehicle Forge → Preview support report. Review the JSON before saving a new file. Only known host labels, adapter state, issue levels and fixed event categories can appear. Custom names, raw messages, paths, credentials and model data are omitted. Classification by keyword can be approximate. Add the precise synthetic reproduction steps by hand. Raw build logs remain private.

For setup and recovery see [resource preparation](RESOURCES.md) and [release notes](RELEASE.md).


On first startup Studio creates only application settings and lightweight runner profile metadata. Default Projects, Builds and Installed folders are initialized when needed. A custom workspace receives all new projects, packages, prepared resources, runner builds, and Studio job output. New runner sessions keep their private startup snapshot under RunnerSessions in that workspace. Launch Game can reuse a matching verified VODKA launcher’s existing player data, preferences and cache directories, publishing only a verified managed add-on provider there. The launcher’s saves stay authoritative and a previously shared profile cannot silently fall back to private saves when the launcher storage becomes unavailable. If no matching launcher configuration exists, the session uses its private data and cache. Changing workspace does not duplicate or move existing sessions. The compact modded game environment must be on the original game files volume so its protected shared references work.
