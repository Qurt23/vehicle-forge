# Try Kestrel

Before preparing resources, choose **Settings → Workspace** if you want to use another drive. See [workspace location and migration](WORKSPACE.md#workspace-location). Existing installations keep their current paths until you choose to switch.

Select **Explore the Kestrel example** in an empty library or open `examples/kestrel/kestrel.vehicle` beside its GLB. Use **File > Duplicate project** before editing. Compare **Material Preview**, **Solid** and **Wireframe** below the vehicle. See the [Studio guide](WORKSPACE.md) for drag-and-drop import and library management. The editable source contains 23 meshes and six materials. The four named wheel roots contain hub children. Expect front and rear axles at Z −1.36 and +1.36 metres. The example uses an independent engine inertia value of 0.3. Rebuild the model with Python and examples/kestrel/generate.py.

Choose **Local setup → Game Data & Resources → Choose game data folder**. Select the authorized directory and wait for the results. Studio detects the title, prepares supported references and reports any missing original inputs. Use **Advanced** for exceptions. Select your compatible runner separately. The encoder must be installed via the build.

In **Build & Install**, run **Check build prerequisites**, then **Compile vehicle** or **Compile + install**. Check the three geometry tiers, local package validation and the separate startup stage. A compatible isolated host profile and validated companion binaries are required for native launch. If a fingerprint differs, report the version and component. Keep the original game installation untouched. Only export authorized source packages. Do not share generated native output.

If only stock references are available, source validation can use the stock index. Native compilation still requires the component catalog. Compile & install also requires the verified startup changeset. See the [resource guide](RESOURCES.md) for precise prerequisites and supported inputs.

For local Vise Forge profile reproduction see the companion repository's docs/BUILD.md. Build-specific native plugin fingerprints are checked as a complete set. Never authorize unknown binaries by importing their hashes.

[Manage game resources, cache regeneration and standalone Vise Forge profiles](RESOURCES.md)
