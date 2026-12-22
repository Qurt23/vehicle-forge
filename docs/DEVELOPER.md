# First change in Vehicle Forge

Choose this repository for editor logic, import, native linking or runtime state. Choose Vise Forge for the in-game menu, optional host adapter and VFS. Start with [the pinned Windows environment](BUILD.md). Launch the environment interpreter with studio/main.py. Open Kiri ’86 and run Validate project. The [tour](WORKSPACE.md) identifies the expected offline result.

## Small test-driven change

Add a synthetic log line to studio/test_release.py. Assert that an event containing a made-up private path produces a known category and that the path never appears in the JSON. Add a fixed category in studio/support_report.py if needed. Run python tools/regression.py. Reopen the preview to verify the change, then rebuild using tools/Build.ps1. Do not add a user-provided string to a report.

## Follow one import

Start at studio/project.py and step through new, validate_with_output and export. Geometry parsing is in compiler/glb_geometry.py. An exchange contains vehicle.json and source assets. The runtime validates the compiled package separately. Trace the profile-specific index writer in vehicle_runtime/library.py and session compilation in vehicle_runtime/startup.py. Use [the developer interfaces](API.md) and [architecture](ARCHITECTURE.md) before changing schemas.

Reproduce failures with a small synthetic asset and keep logs local. Document each migration and add a negative test for unsupported versions. Submit focused changes using the [contribution checklist](../CONTRIBUTING.md).

## Studio interaction contract

Start in `studio/design.py` for colours, dimensions, spacing and focus behaviour. Use the existing Qt shell, property pages and activity strip for new workflows. Preserve tooltips, keyboard access, scalable icons and text status. Prefer collapsible expert sections and scrollable forms to another permanent panel. Check viewport-only mode, narrow section selection, hierarchy access and the saved splitter layout. Source guides follow the editing context until the user switches them manually.

- First launch and Settings share RunnerSetup. A detection result can suggest a location. Only verified compatibility, an authorized resource set and a valid pairing can activate a profile. Recheck changes before deployment. Never infer approval from a path or a family name.
- Read single-file sources in the background. Prepare a candidate before replacing the document. Disambiguate real choices and retain manual entry points. Keep the old document on cancellation or failure. Avoid accepting an optional donor decision on behalf of a user who requested review.
- Use package preflight, the worker and revision-checked publication. A receipt can suppress a repeat replacement question only when the project and revision match. It cannot grant runtime trust. Keep previous versions outside discovery, under the managed installation root. Verify startup separately and offer recovery without repeating a successful installation.
- Use a measured stage count or indeterminate progress. Expose useful recovery, detailed local logs and safe copies. Never allow interruption after the commit marker is taken. Do not equate a successful compile or a valid preview with gameplay acceptance.
- Run the launcher and desktop tests plus the full regression suite. Exercise real widgets, drag and drop, invalid inputs, profile switching, mixed storage, missing dependencies and small windows. Test authorized installs from a fresh Windows snapshot with no development environment. Record any unmet prerequisites and repeat the corrected flow on another clean start.
