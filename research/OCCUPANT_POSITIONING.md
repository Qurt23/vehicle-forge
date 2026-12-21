# Native occupant positioning research

This local investigation separates the editable vehicle coordinates, native bind pose, and the animated occupant pose. No vehicle or donor-specific compensation is enabled by these research tools.

## Original behavior (before this milestone)

- `studio/fit_scene.py::guides` constructs a fixed human illustration from an anchor, a yaw and estimated source units. It is not a pose sampled from the game. A hand that appears to touch an imported wheel in this illustration does not establish a native IK result.
- `compiler/complex_drawable.py::scene_instances` computes the actual axle-based source fitting transform. `compiler/seat_group.py::anchor_offsets` uses that transform to map the editable anchor to vehicle space, then the existing experimental compiler translates a seat-base leaf. The occupant marker, moving hierarchy, layout and steering controls can have different native transforms. The current seat writer assumes a pinned resource layout and is not a donor-independent skeleton writer.
- `research/startup_package.py` prepares native fragments and inherits a vehicle layout unless a supported alternative is explicitly selected. `compiler/complex_drawable.py::parts` normally binds unassigned interior geometry to the chassis. The steering-wheel joint remains in the donor skeleton regardless of the location of a visible imported wheel.

## Read-only native evidence

The optional `occupant_pose_observer` uses the existing Vise SDK invocation interface and the previously validated bone lookup, world-position and world-to-vehicle-coordinate natives. It captures named body joints, both front occupant slots, the seat/steering hierarchy and vehicle speed. Missing joints are recorded as `null`. No tasks, animation, IK, model or transforms are changed. The existing runner component fingerprints remain verified; the observer is a separate opt-in research plugin.

In the isolated VODKA 0.8.1 session the same player was sampled in the Kiri and an existing Deviant-based test add-on. The Kiri package was restored to its earlier saved seat-base-only configuration before the test. The later experimental compensation and steering changes are preserved on a separate local branch and are not active here.

- During the Kiri idle capture, 24 of 25 requested occupant position observations were available, including both hands and feet; `SKEL_Neck_1` was unavailable under that name. The driver root matched the live driver marker. From initial entry to stable seated animation its height changed by approximately 0.075 m, while the steering joint also moved. The right-hand distance to the native steering center varied from approximately 0.16 to 0.42 m even at zero speed. A constant seated mannequin cannot reproduce these distinct observed animation states.
- In a stable Deviant sample the driver marker was about 0.032 m forward, while the pelvis was about 0.10 m behind the vehicle origin. In a stable Kiri sample the corresponding values were about -0.173 m and -0.148 m. These relative offsets differ between the tested native layouts; using a shared fixed correction would be unjustified. Entry/exit samples are excluded from neutral-pose comparisons.
- The Kiri source steering mesh bounds and native joint readback placed the visible wheel center approximately 0.24 m farther forward than the inherited steering joint. This establishes a distinct steering-anchor mismatch in that validation case. It does not establish the full native hand IK target contract or justify changing every imported steering mesh.

The full captured coordinates and images are local diagnostics and are not committed. These samples cover stationary driver poses on two add-on donors. Passenger poses, stock vehicle comparison, moving/turning phases and other characters have not been accepted. World bone rotation natives are declared in the Vise headers, but their exact invocation contract has not been validated in this experiment; joint positions alone describe the sampled skeleton segments, not the complete bone rotation matrices, finger pose or animation blending state.

## Source-space readback

`occupant_pose_readback.py` calculates the inverse of the actual fitted placement, converts native vehicle axes back to oriented source axes and carries missing observations through unchanged. The model identifier must match the selected project. A round-trip numerical check on captured Kiri joints recovered every available native position through the actual geometry-fit matrix. A separate local Studio viewport experiment rendered the measured frame rather than the synthetic guide; two captured hand poses were visibly different. This proves a measured-pose preview can work without empirical offsets. Matching model ID alone is insufficient to identify a specific compiled revision; a future integrated capture must associate a sample with the exact installed package, source digest, fitting transform, title/runner and occupant/seat state.

## Design established by the initial investigation

1. Record actual native joint positions (and verified bone rotations when available), seat markers, steering targets, occupant identity, animation/steering state and package provenance in a local capture. Map those observations into editable source coordinates using the actual compiler placement, not a scale estimate or an invented posture.
2. Show that frame explicitly as a measured native pose. When no matching capture exists, label an offline guide as estimated or unavailable. For edits made since a capture, show the requested anchor separately and identify animated pose predictions as unverified. Invalidate outdated capture associations whenever source geometry, donor/layout, configuration or package identity changes.
3. Generalize the native compiler from fixed offsets to validated skeleton resource pointers and bind/inverse-bind transformations. Resolve semantic seat and steering targets from the chosen layout and imported component geometry, preserving hierarchy and sharing. Verify every written tier and run controlled native readback before claiming seat, yaw or steering correspondence. The existing donor-specific seat writer is not evidence that these transformations are universally supported.
4. Driving animation and IK select and move the hands, pelvis, feet and torso over time. A static bind-pose change cannot ensure the same hand contact in every frame or force an idle animation to hold the wheel. The solver must determine the actual native target and layout contracts, prove compatible wheel positioning and articulated movement, and distinguish between a recorded pose, a requested position and a prediction. No native IK overrides or gameplay scripts are used here.

## Implemented local milestone

- The compiler resolves named seat markers, sibling seat bases and steering joints from the selected donor skeleton. It validates descriptor, bind and inverse-bind references before writing. The source-to-native placement is the actual geometry fit. The same mapping is applied to all three generated tiers using the selected donor's own reference resources.
- A unique semantic steering mesh supplies an automatic source target, with a plane-derived direction when its geometry supports a reliable plane fit. Ambiguous targets can be positioned manually in Seats & Occupants. Enabling **Compile native occupant anchors** applies both seat and steering targets. Native seat yaw is still preview-only.
- Each successful native build records its exact placement, asset digests and package revision locally. **Read native pose** checks the live runner session and installed revision against this record. Choose Latest, Stationary or Moving to read actual body joint positions from the optional `occupant_pose_observer` research plugin. Orange segments show the observed pose or a single edited preview, green marks the observed steering center, and blue marks the requested steering target. An unobserved configured seat retains its estimated guide, explicitly identified in the status. Offline occupant guides remain estimates. An observer must be built with the local Vise SDK headers via the existing research CMake project and loaded in an authorized test profile; it is not included in the standard runtime pairing.

### Native validation on the regular VODKA 0.8.1 ABI-1 host

| Test | Result |
| --- | --- |
| Kiri / Phoenix driver anchor | Measured root displacement approximately (0.029, 0.149, -0.023) m against requested (0.029, 0.150, -0.023) m. |
| Kiri steering target | Native wheel center moved toward the imported steering geometry; moving hand-to-mesh median distances improved from approximately 0.243/0.230 m to 0.119/0.126 m (left/right) compared with the position-only intermediate test. |
| Deviant test add-on | Native driver root moved 0.070 m forward and 0.020 m upward; steering center moved approximately 0.060 m forward and 0.020 m upward, matching the independently configured test targets. |
| Moving driver samples | Kiri: 15 moving observations, maximum sampled speed 18.139 m/s. Deviant: 7 moving observations, maximum 14.72 m/s. The maintainer drove and steered both vehicles and considered the corrected Kiri pose visually close. |
| Studio | Exact installed-package captures for both donors were read and displayed using the same fitted placement. All three native tiers were structurally checked. |

Animated gripping, individual joint rotations and fingers, rear occupants, passenger animation, arbitrary future donor layouts and the visible imported steering wheel's articulation remain unverified. The game still owns animation and IK, and its moving hand positions can differ from the requested geometric target. No fixed compensation or artificial grip override is introduced. Captures contain local test data and are kept outside source control.


## Offline passenger reference animations

The stock model definitions in the existing fingerprint-verified startup catalog contain the occupant layout hash at the already established layout field. Phoenix and Deviant both use `0xf55e6dcf`, which resolves by name hash to `layout_car_classic_two_seater`. Other stock definitions use `layout_car_classic`, `layout_car_standard`, or `layout_car_sports`; the experimental alternative layout selects the existing sports layout from the same metadata. The offline preview selects the corresponding family of front-right normal/base animation dictionaries. The precise animation-task selection and subsequent IK for a live passenger are still unverified.

SixNG's GPL-3.0-only animation reader at revision `cee1b17a89024c4874d4928d74c968c008bb197d` decoded the locally supplied `anim.rpf` clips and exported the native human skeleton as an animation-only GLB. The `reference` clips for Classic, Standard and Sports each produced two keyframes and 24 displayed named joints. Studio evaluates the first keyframe's joint hierarchy and maps glTF Y-up metres back through the compiled fit, placing the clip's entity origin at the editable passenger seat. This preserves authentic joint proportions, arm and leg placement and layout-specific posture. The generated pose data are local workspace files, not part of the repository. A measured passenger pose takes precedence if available.

To prepare them on a new authorized workspace, build the pinned [SixNG source](https://github.com/holdmysocks/SixNG/tree/cee1b17a89024c4874d4928d74c968c008bb197d) with `cargo build -p sixng-cli --no-default-features --release`. Run the following from the Vehicle Forge source checkout with its documented Python environment active:

```powershell
python research/prepare_passenger_pose.py --sixng <path-to-sixng.exe> --game-data <original-game-directory> --work <local-index-directory>
```

The helper validates the selected title, uses the local archive indexes and caches the sampled joint coordinates under the active workspace's `GameData/OccupantPoses`. No game launch, shader compilation, changes to original archives or manual preparation of each imported vehicle are required. The source-built SixNG CLI is a research-time dependency for this one-time preparation; Studio itself reads the resulting local pose cache. Runtime animation blending, character variants and native passenger IK remain to be validated. Layouts without a recognized mapping or prepared cache retain the existing editing guide.


## Passenger translation and steering articulation follow-up (issues #30 and #31)

The local observer now records each front seat independently, including 38 optional named finger joints and heading relative to the vehicle. Studio retains the most recent matching sample for each occupant in the selected movement state. These samples need not be simultaneous; the UI identifies the recorded sample for each seat. Missing joints and older captures remain supported.

The seat compiler can experimentally rotate the paired marker and seat-base leaves in the common native coordinate frame. This opt-in serializes the rotation consistently across all three tiers; it does not change the default behavior of existing projects. The game continued to set the occupant's heading independently. The editor identifies yaw as experimental and cannot promise a rotated native occupant. The native `VEHICLE_LAYOUT_SET_FILE` resource was identified in the authorized local title data, but its hashed mapping to runtime animation tasks and hand targets is unresolved. No speculative IK or animation override is applied.

A uniquely identified separate steering-wheel mesh is assigned to the donor's native `steeringwheel` joint and retains the native per-vertex deformation ownership encoding. Lower tiers without original steering geometry can reuse the selected donor's higher-tier records only when the joint index and bind matrix match. Ambiguous or combined meshes are not automatically assigned. The implementation uses each donor's own data and does not change the stock vehicle resources.

### Isolated VODKA 0.8.1 observations

- Kiri using Phoenix: a requested approximately 44.4 mm passenger forward translation produced approximately 44.1 mm of observed native occupant-root movement. The passenger was sampled while stationary and moving, including seat transitions. A requested +15 degree experimental yaw was present in the compiled tiers, but the stable native passenger heading remained zero relative to the vehicle.
- Deviant-based test add-on: a requested 40 mm forward translation produced approximately 40.2 mm of native occupant-root movement. Stationary passenger observations were obtained before and after the edit, and moving observations were obtained on the baseline. A serialized -12 degree experimental yaw did not change the stable native heading. The test model does not contain a separate imported steering-wheel mesh.
- Kiri's separately modeled steering wheel had 181 vertices assigned to the steering joint in all three native tiers (including both internal medium-tier levels). The actual local native packages passed structural and installation preflight. The regular approved ABI-1 components were retained.
- The optional observer additionally samples the native normalized steering value and world/last-drawn joint rotation. The title's native wrappers were checked for argument widths before invoking the read-only methods. Kiri returned both negative and positive steering values, with the last-drawn steering joint responding and returning to its centered rotation at zero input. These readings confirm native joint articulation, while separate close-up visual verification of the imported geometry and exact hand/finger contact remains outstanding. A stock Phoenix was also entered and measured with 38 finger joints available and changing steering observations. The stock spawn subsequently timed out in the menu; no crash was observed. The maintainer reported driving both the stock vehicle and the Deviant test vehicle, but this final rotation capture contains no identifiable Deviant sample. Its earlier driver and passenger measurements remain the basis of the Deviant validation.

The captured body and finger poses are actual animated joint positions, not an IK solution. In particular the runtime can move hands and fingers independently of the wheel target. Full native orientation fidelity, exact grip contact and broader donor/character/seat validation remain open under issues #30 and #31. The captured files and title resources remain local.


## Offline driver animation and editable steering plane follow-up

The existing local animation preparation helper now samples both front occupants. For the recognized layout families Classic, Standard and Sports, the driver clip is the native front-left two-hand steering dictionary's `reference` clip. All three local exports contained 66 named observations, including 38 finger joints and four IK helper joints. The separate `steer_fixed_grip_no_lean` and `steer_free_grip_no_lean` clips also exist. Their playback phase and runtime blending are not yet mapped to vehicle input. The prepared references are generated once from authorized local resources and work without a running game. Studio displays them when no matching measured pose exists. The offline references retain the animation's heading even if the requested seat yaw changes; the native-heading mismatch is explicit.

This is an authentic animation reference, not a reconstruction of the runtime IK solver. For example, the Classic steering reference's left IK helper coincides with the left hand, but its right helper does not coincide with the right hand. A right-helper coordinate alone cannot establish the actual grip target. Comparison of the earlier moving Kiri observations against the Classic reference relative to occupant origin gives median differences of approximately 45 mm at the head, 218/138 mm at the left/right hands and 266/320 mm at the feet. A moving stock Phoenix sample also differed from that reference (43 mm head, 230/168 mm hands, 183/227 mm feet). Thus the raw reference itself cannot predict exact runtime hand contact, even for an original vehicle. The diagnostic observer now also records native `SKEL_ROOT`, hand and foot IK helper coordinates and last-drawn seat marker, seat base and mover orientations, allowing distinction between animation overrides and serialized transforms.

The `MoVE` v19 animation network reader in the existing local SixNG checkout decoded 149 files and 534 IK nodes. The hashed static clip dictionary identifiers did not resolve to the in-seat animation dictionary names in the bounded lookup, and the identified native vehicle layout set resource's two root maps did not directly contain the known 32-bit layout or seat names. This does not establish a native IK parameter contract. No synthetic grip correction or guessed native parameter is applied.

Studio now accepts an optional steering plane normal in oriented source XYZ coordinates. The compiler uses the inverse-transpose of the same fitted placement matrix to transform the plane normal, retains the native lateral roll convention and writes the rigid steering joint consistently across resource tiers. Leave the field empty to use geometry-derived orientation. The preview shows the requested plane direction. This control is experimental pending runtime verification of orientation and hand contact. A nonzero finite normal and a valid target are required.

A third local validation project, a GTA V-derived Urus, already had source seat joints and separately modeled steering geometry. A manual steering target offset and 20-degree change to the source plane were compiled alongside an experimental -12-degree passenger yaw. All three generated tiers and both medium internal levels contain 3,575 steering-bound vertices. The serialized wheel pivot is approximately (-0.3371, 0.3866, 0.5587) m, the wheel axis approximately (-0.0007, 0.9975, -0.0704), and the passenger marker yaw -12 degrees. Structural and package preflight passed. The original source project was not edited.


## Runtime adjustment and animation phase investigation

The regular isolated VODKA 0.8.1 session captured 117 Urus driver observations, including 17 above 1 m/s and steering input in both directions. The character model identifier matches the decoded `player_story000_01` rig. This allowed separation of native character proportions, parent joint motion and animation pose differences without changing the add-on or runner.

### Native body scale

The appearance model's locally decoded outfit list records the default outfit's body scale. In the captured character's case the value is 1.027. The observed upper-arm, forearm, thigh, calf and finger lengths were approximately 2.7% larger than the unscaled clip. The metadata-derived scale reduced the median long-limb length ratio (observed / predicted) to 1.00004 in Kiri, 0.99995 in the Deviant test, 1.00004 in Urus and 1.00008 in the available moving stock Phoenix sample. The correction is now read from the selected reference character's native outfit entry during local preparation and applied about the clip root, preserving root motion. No model-specific offset or empirical scale is embedded. Older generated reference files can be refreshed with the existing preparation helper. Different outfits/characters may require their own reference and scale.

### Native mover hierarchy

The compiled bind transforms and observed joint coordinates were compared in vehicle space. The native driver entity origin tracks the **live** seat marker, which can move after entry. The following median moving observations are displacements from each package's own serialized bind pose (X right, Y forward, Z up, metres):

| Validation case | Driver seat mover | Steering reach mover |
| --- | --- | --- |
| Kiri / Phoenix | (-0.0000, -0.0198, -0.0750) | (-0.0000, -0.0316, 0.0148) |
| Urus / Phoenix | (0.0000, -0.0198, -0.0750) | (0.0000, -0.0317, 0.0148) |
| Original Phoenix | (0.0002, -0.0200, -0.0750) | (-0.0000, -0.0321, 0.0148) |
| Deviant test add-on | (-0.0005, -0.0033, -0.0468) | Not present in this skeleton |

These are runtime measurements, not compiler offsets. The Urus driver seat marker, seat base and seat back all inherited the mover's translation. The passenger mover remained at bind while unoccupied; the actual last-drawn passenger marker and base both retained the exactly serialized -12-degree yaw. Previous occupied passenger captures showed zero relative entity heading despite serialized marker yaw. This confirms that marker orientation alone is insufficient to identify the native task's heading constraint; a newly occupied Urus passenger capture is still pending.

The Urus steering column shifted approximately (-0.0002, -0.0318, 0.0148) m in a centered stationary sample, and the wheel's drawn X rotation shifted from the serialized approximately -0.0704 rad to -0.1265 rad. Applying the measured differential rotation to the wheel's bind offset from the observed column pivot reconstructs the live wheel pivot with approximately 0.22 mm residual in that sample. This establishes that parent reach/rake adjustments explain the apparent discrepancy even when the child joint is serialized correctly. The same offsets must not be baked into other vehicles; Deviant has a different hierarchy and runtime adjustment. The native metadata or task parameters that choose the mover values offline remain unresolved.

### Animation phase and IK limits

The animation sampler now evaluates distinct channel timestamps using glTF linear or step interpolation and shortest-path quaternion interpolation, so the 25 exported samples of the Classic `steer_fixed_grip_no_lean` clip can be compared consistently. The local `compare_occupant_animation.py` tool fits a rigid alignment using torso landmarks alone, holds hands and feet out of the fit, and compares the static reference against the best torso-matching phase. After the metadata-derived scale correction, residual hand/foot errors remained substantial:

| Case | Moving samples | Median left/right hand error, torso-aligned reference | Median left/right hand error, best torso phase |
| --- | ---: | --- | --- |
| Kiri | 17 | 188 / 137 mm | 159 / 176 mm |
| Urus | 17 | 174 / 152 mm | 242 / 219 mm |
| Deviant | 12 | 165 / 373 mm | 262 / 285 mm |
| Stock Phoenix | 1 | 202 / 202 mm | 202 / 202 mm |

Phase selection here uses the actual observed torso and therefore is an optimistic diagnostic, not an offline predictor. The Urus left hand and `IK_L_Hand` were coincident in the captured moving observations, whereas the right hand and `IK_R_Hand` differed by a median approximately 1.03 m. The helper is not necessarily active for both hands; forcing both hands to those positions would be incorrect. The native `IS_ENTITY_PLAYING_ANIM` and `GET_ENTITY_ANIM_CURRENT_TIME` wrappers in title build 1.0.2.1 accept a 16-byte entity handle and two 32-bit identifiers (the former also a flags word). Their shared query helper compares a resolved animation object to one pointer in the selected animation task. Static analysis does not show enumeration of a blended MoVE graph or evaluation of all IK constraints. A second lookup against decoded MoVE **node hashes** (rather than static dictionary names) located the actual steering subnetwork in `anim.rpf@105ae8000`: root `74d5e091` hashes to `steering`, and its Clip node `4fa8ca8d` matches `steer_fixed_grip_no_lean`. It resolves its input from parameter `e71bd32a` (`clip`), not a fixed dictionary entry. The containing resource also has a `motiontree` network with an IK node, PoseModifier, SecondaryMotion, capture/merge/filter nodes and transitions gated by runtime requests and flags. One such flag `512ab651` has a unique immediate reference in the title executable at RVA `0x04F991EC`; the surrounding routine passes the flag and zero to the graph parameter setter at RVA `0x04FFB0B0`, which looks up a typed field and stores a value. This is direct static evidence of externally supplied graph state. The decoded graph alone does not provide the live parameter values, input frames or solver results. Consequently the animation phase, blend weights, active IK constraints and runtime mover state cannot yet be reconstructed from the available static reference alone. The code does not claim exact offline poses or modify the native solver.

To reproduce the offline comparison, supply a locally captured observer log, the matching compiled or original fragment, the decoded reference clip, and the local SixNG ped model index:

```powershell
python research/compare_occupant_animation.py --log <vise.log> --model-hash <native-model-hash> --fragment <matching.zft> --style classic --role driver --character <native-character-name> --ped-index <ped_models.json> --reference <reference.glb> --phase-clip <fixed-grip.glb> --min-speed 1
```

Only locally authorized resources are used. The tool reports residuals and joint displacements without changing a project or native installation. Issues #30 and #31 remain open.
