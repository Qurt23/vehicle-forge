# Try Kestrel

Open examples/kestrel/kestrel.vehicle beside its GLB. The editable source contains 23 meshes and six materials. The four named wheel roots contain hub children. Expect front and rear axles at Z −1.36 and +1.36 metres. The example uses an independent engine inertia value of 0.3. Rebuild the model with Python and examples/kestrel/generate.py.

Use Vehicle Forge → Local setup to select an authorized unmodified 1.0.2.1 title beside levels.rpf and packs.rpf. The encoder must be installed via the build. Supply the matching original component catalog PSO and core_vehicle_nonrpf XML from an authorized resource provider. Exact digests appear in compiler/reference_data.py. Automatic acquisition of these last two inputs remains open. Use the same setup to regenerate references. Generated data stays under the local VehicleForge application directory.

Open Build & Install and choose Compile or Compile & install. Check the three geometry tiers, local package validation and the separate startup stage. A compatible isolated host profile and validated companion binaries are required for native launch. If a fingerprint differs, report the version and component. Keep the original game installation untouched. Only export authorized source packages. Do not share generated native output.

If your authorized provider offers a directory of original loose resources, choose **Game Data & Resources → Discover** in Local setup. Use a small dedicated folder. Studio looks for a 581576-byte component PSO and a 1594-byte original changeset and requires both exact digests. File names do not matter. The catalog supplies component associations and the XML preserves the original declarations when producing the additional streaming entries. This option cannot unpack protected archives. Without the inputs, Validate checks source assets only. Compilation still requires the complete stock identity index.

For local Vise Forge profile reproduction see the companion repository's docs/BUILD.md. Build-specific native plugin fingerprints are checked as a complete set. Never authorize unknown binaries by importing their hashes.

[Manage game resources, cache regeneration and standalone Vise Forge profiles](RESOURCES.md)
