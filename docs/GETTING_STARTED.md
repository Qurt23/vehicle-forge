# Try Kiri ’86

Before preparing resources, choose **Settings → Workspace** if you want to use another drive. See [workspace location and migration](WORKSPACE.md#workspace-location). Existing installations keep their current paths until you choose to switch.

## Offline editor checklist

- [ ] Follow the [Windows build guide](BUILD.md) and run `./tools/Start-Studio.ps1 -VerifyOffline`. The check opens the bundled example offscreen and exits successfully without GameData.
- [ ] Run `./tools/Start-Studio.ps1`. Select **Explore the Kiri '86 example** in an empty library or open [kiri86.vehicle](../examples/kiri86/kiri86.vehicle) beside its GLB. The vehicle appears in Material Preview.
- [ ] Run **Validate project**. Source validation works without a runner. Use **File → Duplicate project** before editing the example.

Compare **Material Preview**, **Solid** and **Wireframe** below the vehicle. See the [Studio guide](WORKSPACE.md) for drag-and-drop import and library management. The original GLB contains 30 meshes, eight materials and 13 images. Auto Import detects four named wheel roots, estimates a 2.459 m wheelbase and 1.422 m tracks, and rotates the model into the expected orientation. The saved example uses Phoenix, native wheels, estimated seat guides and a separate engine-inertia value of 0.3. Review the [asset attribution and import findings](../examples/kiri86/README.md).

## Native setup checklist

- [ ] Open **Settings → Runner profiles and compatibility** and select your runner folder. Studio identifies the executable and shows its version and preparation status.
- [ ] Continue to **Original game files**, select your authorized game directory and confirm processing. Studio prepares the local reader and required resources automatically. Wait for **Resources ready**. See [resource troubleshooting](RESOURCES.md) for missing inputs.
- [ ] Click **Continue → Prepare**. Studio checks tools, prepares missing runner components and the compact modded game environment, and asks for approval of the exact local pairing if needed. Click **Finish** when ready. See the [Quick Start Guide](QUICK_START.md) and [runner compatibility](RUNNER_PROFILES.md).
- [ ] Open a vehicle. In **Build & Install**, run **Check build prerequisites**, then **Compile + install**. Review the package preflight and confirm installation. The installed model should appear in that profile.
- [ ] With the game closed, click **Launch Game**. Studio prepares pending startup changes and starts the selected runner. Check the vehicle list in Vise Forge. Keep the original game installation untouched. Only export authorized source packages. Do not share generated native output.

If only stock references are available, source validation can use the stock index. Native compilation still requires the component catalog. Compile & install also requires the verified startup changeset. See the [resource guide](RESOURCES.md) for precise prerequisites and supported inputs.

For local Vise Forge profile reproduction see the companion repository's docs/BUILD.md. Build-specific native plugin fingerprints are checked as a complete set. Never authorize unknown binaries by importing their hashes.

[Manage game resources, cache regeneration and standalone Vise Forge profiles](RESOURCES.md)
