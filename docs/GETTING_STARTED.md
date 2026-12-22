# Try Kiri ’86

Before preparing resources, choose **Settings → Workspace** if you want to use another drive. See [workspace location and migration](WORKSPACE.md#workspace-location). Existing installations keep their current paths until you choose to switch.

## Offline editor checklist

- [ ] Install [64-bit Python for Windows](BUILD.md), extract the whole project and double-click **Start Vehicle Forge.pyw**. Approve a verified download or choose matching local packages.
- [ ] Select **Work offline** to edit without game files. Choose **Explore the Kiri '86 example** or open [kiri86.vehicle](../examples/kiri86/kiri86.vehicle) beside its GLB.
- [ ] Run **Validate project**. Source validation works without a runner. Use **File → Duplicate project** before editing the example.

Compare **Material Preview**, **Solid** and **Wireframe** below the vehicle. See the [Studio guide](WORKSPACE.md) for drag-and-drop import and library management. The original GLB contains 30 meshes, eight materials and 13 images. Auto Import detects four named wheel roots, estimates a 2.459 m wheelbase and 1.422 m tracks, and rotates the model into the expected orientation. The saved example uses Phoenix, native wheels, estimated seat guides and a separate engine-inertia value of 0.3. Review the [asset attribution and import findings](../examples/kiri86/README.md).

## Native setup checklist

- [ ] Use **Runner setup** or **Settings → Runner → Change runner**. Choose the folder containing your game runner.
- [ ] Confirm the authorized game location if prompted. Supply any missing inputs described in [resource troubleshooting](RESOURCES.md).
- [ ] Studio checks tools, prepares missing components and requests approval of new local pairings. See the [Quick Start Guide](QUICK_START.md) and [runner compatibility](RUNNER_PROFILES.md).
- [ ] Open a vehicle and choose **Compile & Install** with the game closed. Review any installation conflicts. Check **Installed vehicles** in the library.
- [ ] With the game closed, click **Launch Game**. Studio prepares pending startup changes and starts the selected runner. Check the vehicle list in Vise Forge. Keep the original game installation untouched. Only export authorized source packages. Do not share generated native output.

If only stock references are available, source validation can use the stock index. Native compilation still requires the component catalog. Compile & install also requires the verified startup changeset. See the [resource guide](RESOURCES.md) for precise prerequisites and supported inputs.

For local Vise Forge profile reproduction see the companion repository's docs/BUILD.md. Build-specific native plugin fingerprints are checked as a complete set. Never authorize unknown binaries by importing their hashes.

[Manage game resources, cache regeneration and standalone Vise Forge profiles](RESOURCES.md)
