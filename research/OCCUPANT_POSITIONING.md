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
