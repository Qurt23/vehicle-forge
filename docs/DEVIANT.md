# A second four-wheel donor on 1.0.2.1

Deviant is an experimental template for a fitted, two-door car. Phoenix remains the default. The vehicle class field changes classification only.

## Reproduce the donor regression fixtures

Use a separate test library and the authorized inputs in [Game Data & Resources](RESOURCES.md). Keep the game closed during preparation. Complete the [runner setup](QUICK_START.md) once. Choose **Deviant · Experimental** in the import dialog or **Advanced / Skeleton → Review donor and panels**. When the fit passes source validation, Studio automatically prepares the three additional checked fragments from `levels.rpf` and the vehicle information from `packs.rpf`. Previously prepared resources are kept usable if preparation fails. Subsequent scans preserve a prepared Deviant cache. No environment variable or separate extractor is required. Compiling requires the matching component catalog, title, packs, local encoder and original `data.rpf` handling catalog. Startup also requires the verified vehicle changeset and a compatible isolated runner.

For the optional synthetic donor test fixtures in the [developer environment](BUILD.md#developer-commands), close Studio and generate the projects in two **new** directories outside the checkout. The generator uses the local bind pose to place the hubs, seats and panel edges. These fixtures isolate native hinge and fit behavior independently of the bundled Kiri ’86 reference.

```powershell
$pair = Join-Path $env:LOCALAPPDATA ("ForgeExamples-" + [guid]::NewGuid())
$studioEnv = Get-Content build/studio-envs/current -Raw
& "./build/studio-envs/$studioEnv/Scripts/python.exe" tests/fixtures/panel_vehicle/fitted.py phoenix "$pair\Phoenix"
& "./build/studio-envs/$studioEnv/Scripts/python.exe" tests/fixtures/panel_vehicle/fitted.py deviant "$pair\Deviant"
$pair
.\tools\Start-Studio.ps1
```

Open **fixture_panel_vehicle.vehicle** and **fixture_panel_vehicle_d.vehicle** in their respective folders. The project files carry the fitted settings. Validate and compile each, then use the same isolated runner library for both. Use a fresh library for the synthetic test IDs. Keep the generated files and native resources local.

## Import another model

The bundled Kiri ’86 is configured for Phoenix. Its body has no separate front door meshes, so the original asset does not satisfy Deviant’s explicit panel requirements.

1. Complete the normal GameData setup. Choose **File → New vehicle**, **Import model** or **Auto Import Vehicle**. Select a GLB or glTF source, review the identity and choose **Phoenix** or **Deviant**. Fixed bodies can use Phoenix.
2. For Deviant, select the two front doors, hood and trunk by mesh instance or source primitive. Split fused surfaces in the source editor first. If wheel detection needs manual correction, open on Phoenix, fit the four native hubs, then choose **Skeleton → Review donor and panels**. A source facing positive Z must be reoriented so the front points toward negative Z.
3. Studio checks the proposed Deviant fit on a copy. It checks dependencies, panel ownership and hinge positions before applying the choice. Incompatible handling, invalid seating targets, paint and optional donor exclusions block the change. Review those settings on a copy of the project. Cancelling keeps the current donor. Existing projects keep their saved settings until edited.
4. Save the project and reopen it. Verify the donor, wheel centers and panel locations in the fitted previews. Check **Vehicle → Lighting** and review [lamp assignments](LIGHTING.md). Compile and check the package before installing into an isolated library. Changing a project does not rebuild the installed package or startup automatically.

### Evidence and limits

The fitted examples use explicit selectors. In the maintainer's [review](https://github.com/zexrox/vehicle-forge/pull/27#pullrequestreview-6424667652), the Audi, Skoda and VW imports drove on Phoenix without automatic panel assignments. The fitted Deviant had no imported lamp primitives. Its inherited lamps alone cannot establish imported lighting behavior.

The example compiler reports hinge gaps of 0.222 and 0.092 vehicle units for the Phoenix hood and trunk, and 0.040 for the Deviant trunk. Review those offsets in motion. A local, manually fitted non-Kestrel coupe on Deviant passed offline checks for all four panels and separate front indicator and tail lamp covers at all four drawable levels. In an isolated test, the driver reported normal entry, driving, panel motion and light response on the intact vehicle. The donor panes were visible alongside the imported glass, and front and rear light output was offset. The hood stopped opening after a heavy impact. The doors and trunk still opened. The cause of the hood behavior is unknown. Automatic panel recognition and broader articulation are tracked in [#13](https://github.com/zexrox/vehicle-forge/issues/13).

Use **Vehicle → Lighting → Light emitters** to check the current donor before compiling. The Deviant reference exposes ten supported emitter joints, including a single headlight per side. Manually placing all ten at the imported lenses was verified by reading back the three compiled tiers. Projected light, visibility of retained lamps and emitter behavior with the updated companion menu still need a separate in-game check.

The combined integration was checked using both fitted synthetic Kestrels on the same isolated VODKA 0.8.1 profile. Studio compiled and installed both, preserving the original installed Kestrel. The shared startup snapshot and donor-specific catalog checked successfully. A fresh GLB import selected Deviant, saved and reopened the project. This is compiler and setup evidence. The contributor previously drove both fitted vehicles and a non-Kestrel Porsche on LMB 0.7.0-hotfix2; a later stock spawn fault matched the existing [Vise Forge #13](https://github.com/zexrox/vise-forge/issues/13). In-world acceptance of the combined source milestone remains open.

### Phoenix hood clearance

The fitted Phoenix has a flat hood. Its generated project uses `fit.omit_visuals` to exclude `bonnet_mu_01b`, `bonnet_mu_01c`, `intakes_filter_01`, `intakes_manifold_01` and `induction_hrmu_base_a`. The last entry controls the optional blower assemblies. The compiler selects the existing empty choice for those assemblies. In Studio, **Phoenix blower assemblies** controls their retention. Existing projects keep their previous selection until edited. Regenerate the fitted project or uncheck these five items and recompile to apply the change.

Check the closed hood at close range and from a distance on several fresh spawns. Open and close the hood, then repeat after contact. The stock Phoenix should retain its original trim choices.

## Project and package contract

For Deviant, set both `template` and `config.donor` to `deviant`. The fitted Deviant requires `fit.private_handling_info: true` with stock coefficients. The fitted Phoenix uses stock Phoenix handling. To match this pair in an older fitted Phoenix project, clear **Independent handling profile** and recompile. Existing projects keep their settings until edited. The pair contributes nine entries to the startup resource manifest, four for Phoenix and five for Deviant. Six are geometry fragments (three per vehicle) declared as streaming files in the changeset; the remaining entries are vehicle information and the private Deviant handling metadata used by the early startup path.

Both examples keep native wheels and set `config.retain_donor_windows: true`. Each retained-window project needs all four panel roles. The examples use this `config.panels` object.

```json
{
  "door_left": [{"node": "DoorLeft"}],
  "door_right": [{"node": "DoorRight"}],
  "hood": [{"node": "Hood", "primitive": 0}],
  "trunk": [{"node": "Deck", "primitive": 0}]
}
```

Selectors name unique mesh instances. Omitting `primitive` assigns all surface primitives of that instance. An explicit primitive is the zero-based source index, including any skipped guides. Lamp and LED splits happen before numbering the final sections. Small details such as handles keep their triangles if simplification would remove them while the panel survives. Ambiguous instances, wheels, conflicting assignments, a fully collapsed panel or implausible hinge locations fail validation. A small nonzero hinge gap can produce a warning. Inspect actual movement and glass clearance in game.

| Dependency | Deviant requirements |
| --- | --- |
| Skeleton and wheels | All three tiers share 290 joints. Use named wheel mounts with about 3.087 m between axles, native wheels, unaltered wheel sockets and the original brake dimensions from the donor catalog. Verify steering wheel motion and suspension. |
| Doors and lids | Bind to `door_dside_f`, `door_pside_f`, `bonnet_mesh` and `boot_mesh`. Preserve the droop parents and the bonnet mesh's approximately 0.00617-unit offset from its pivot. |
| Seating | By default inherit donor seating. Opt-in front seat and steering target translation uses the selected donor hierarchy. Driver anchor and steering target displacements were measured in-game on a Deviant add-on. Arbitrary layouts, passenger animation, native yaw and exact grip remain unverified. |
| Collision and windows | Retain the 53 groups and 54 collision children. Front door children are 42 and 45. Six pane children cover the rear sides (33, 34), windshields (35, 36) and front sides (44, 47). Fit the shell to those shapes. Collision is inherited. |
| Impact behavior | Each generated vertex borrows the full eight-byte slot 17 record from the nearest rigid donor vertex on the same part at the same detail level. The base Deviant uses the parent joints for its lids. This approximates the donor fit. Check that the body stays visible and each panel still moves independently after contact. |
| Lighting | Retain separable lamp sections with their original shader and joint masks. The base model combines lamps and body, so the compiler excludes that combined mesh. Check headlights, tail, brake and reverse lights up close and through detail changes. |
| Front trim | Two optional Deviant groups pair a damaged front bumper with matching grille trim. Use the existing empty choice on the add-on to avoid overlaying its own nose. Check repeated spawns and compare the original car separately. |
| Handling | Clone the donor's private handling map, eight components and two axle records. Keep its stock settings. Phoenix tuning ranges do not cover the Deviant steering default. Handling overrides, optional visual exclusions and native paint overrides are unsupported for this profile. |
| Startup | Each add-on has its own fragments, vehicle info and component links. Deviant also has a private handling key. Keep the donor hull link, all five Deviant body choices and the eligible fallback appearance. Each active drawable level needs its own geometry and buffer descriptors, including both medium levels. |

Project and package versions stay at 1. Packages record the component profile, optional `retainDonorWindows` and per-fragment `panelSections`. The startup index records the donor for each model. Rebuild older experimental packages. Default Phoenix projects need no new fields. The runner ABI is unchanged.

## In-game checks and rollback

1. Verify 327 stock registrations and both add-ons with distinct model IDs. Turn off deletion of the previous vehicle. Spawn the two add-ons in a clear area, leave both visible, enter each and drive each.
2. Check the driver's position, door movement, lids, steering, suspension and lights. Check a gentle front and side impact against solid scenery. Separate basic collision from the damage work in [#24](https://github.com/zexrox/vehicle-forge/issues/24).
3. Test the original Schyster Deviant and Imponte Phoenix separately. Record whether each appears and can be entered and driven, along with any menu timeout. A valid registry record alone cannot confirm this.
4. Record title, runner fingerprint, Startup ABI and pairing for [Vise Forge #9](https://github.com/zexrox/vise-forge/issues/9). Keep results specific to that pairing.

To roll back, remove the fitted examples from the isolated library using this version, rebuild startup without them and restore the previous private startup backup if needed. Phoenix remains the default donor for new projects; its setup does not require the additional Deviant data. Preserve the source projects and existing saves.
