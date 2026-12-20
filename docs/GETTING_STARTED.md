# Try Kestrel

Before preparing resources, choose **Settings → Workspace** if you want to use another drive. See [workspace location and migration](WORKSPACE.md#workspace-location). Existing installations keep their current paths until you choose to switch.

## Offline editor checklist

- [ ] Follow the [Windows build guide](BUILD.md) and run `./tools/Start-Studio.ps1 -VerifyOffline`. The check opens the bundled example offscreen and exits successfully without GameData.
- [ ] Run `./tools/Start-Studio.ps1`. Select **Explore the Kestrel example** in an empty library or open [kestrel.vehicle](../examples/kestrel/kestrel.vehicle) beside its GLB. The vehicle appears in Material Preview.
- [ ] Run **Validate project**. Source validation works without a runner. Use **File → Duplicate project** before editing the example.

Compare **Material Preview**, **Solid** and **Wireframe** below the vehicle. See the [Studio guide](WORKSPACE.md) for drag-and-drop import and library management. The editable source contains 23 meshes and six materials. The four named wheel roots contain hub children. Expect front and rear axles at Z −1.36 and +1.36 metres. The example uses an independent engine inertia value of 0.3. Rebuild the model with Python and examples/kestrel/generate.py.

## Native setup checklist

- [ ] Follow the [native build instructions](BUILD.md) and build the encoder with `./tools/Start-Studio.ps1 -BuildEncoder`. Studio should open with the encoder installed.
- [ ] In **Game Data & Resources**, select your authorized game directory and run **Scan and prepare**. Confirm processing only if authorized. Check for three reference tiers, the stock identity index, component catalog and startup changeset. See [resource troubleshooting](RESOURCES.md) for missing inputs.
- [ ] Select an approved ABI-1 pair in **Settings → Runner profiles and compatibility**. Use **Add executable** if missing, then **Bind isolated game copy** and **Set active runner**. Check [runner compatibility](RUNNER_PROFILES.md) and verify that the profile is ready for startup.
- [ ] Open a vehicle. In **Build & Install**, run **Check build prerequisites**, then **Compile + install**. Review the package preflight and confirm installation. The installed model should appear in that profile.
- [ ] With the game closed, click **Launch Game**. Studio prepares pending startup changes and starts the selected runner. Check the vehicle list in Vise Forge. Keep the original game installation untouched. Only export authorized source packages. Do not share generated native output.

If only stock references are available, source validation can use the stock index. Native compilation still requires the component catalog. Compile & install also requires the verified startup changeset. See the [resource guide](RESOURCES.md) for precise prerequisites and supported inputs.

For local Vise Forge profile reproduction see the companion repository's docs/BUILD.md. Build-specific native plugin fingerprints are checked as a complete set. Never authorize unknown binaries by importing their hashes.

[Manage game resources, cache regeneration and standalone Vise Forge profiles](RESOURCES.md)
