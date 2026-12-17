# Historical research experiments

These are the Vehicle Forge experiments used to study title build 1.0.2.1 and the early Series X runner. The code records the original reference replacement, damage-panel, reassembly and registry experiments. The production SDK does not import these tools. They are outside the public gameplay acceptance.

Only source is provided. Game archives, loose fragments, model exports, captures, registry snapshots, input scripts and instrumented executables and plugins must be supplied or generated locally from authorized inputs. Older captures and build-specific tooling can be necessary for certain modes.

## Set up the Python tools

Run from the Vehicle Forge repository root after installing the normal [Windows Python prerequisites](../../docs/BUILD.md). The compression experiments also need the optional Imagecodecs package. The reassembly and comparison tools can run without launching a game.

~~~powershell
$env:PYTHONPATH = @(
    (Resolve-Path research/historical).Path
    (Resolve-Path compiler).Path
    (Resolve-Path research).Path
) -join [IO.Path]::PathSeparator

.venv/Scripts/python -m pip install imagecodecs
.venv/Scripts/python research/historical/compare_native_pairs.py --help
.venv/Scripts/python research/historical/pack_reference_set.py --help
.venv/Scripts/python research/historical/verify_reference_sections.py --help
.venv/Scripts/python research/historical/import_reference_vehicle.py --help
~~~

The historical path comes first so the legacy metadata experiments use their own copies of the helpers. Close this PowerShell session or clear PYTHONPATH before using Studio.

## Tool and input map

| Tool | Required input or companion |
| --- | --- |
| run_fragment_name_trials.py | Three prebuilt ZFT tiers per variant and their generated manifest.json. For live runs, use the test runner layout below, the baseline evidence/registry-stock-world.json, roundtrip/inline.zlib, and measured registry/stream output. |
| stock_playable_world.py | The test runner layout, a verified stock registry snapshot and matching local Vise menu/runtime research builds. Optional modes use caller-supplied chassis geometry, staged attachments, CDB, FFmpeg or instrumented runner capture. |
| visual_geometry_marker.py, reference_surface.py, import_reference_vehicle.py | Matching loose stored donor tiers under references/stored-reference, and decoded drawable exports under references/models with the historical model.json schema. The procedural control additionally uses a local sdk_test_vehicle_001.glb fixture or the VEHICLE_FORGE_RESEARCH_PROCEDURAL override. The chassis_source option accepts an imported model. |
| attachment_geometry_trial.py | A local authorized archive and a matching decoded levels.json index with resource names and ordered (offset, compressed size, decoded size) stream rows. The compile_tiers and compile_damage_panels functions write loose test ZFTs to a new directory. The historical import entry point can pass panel names and exact attachment stems from its configuration. |
| reference_texture_trial.py, embed-color | A loose stored fragment, its decoded drawable layout, a generated single-texture dictionary containing virtual.bin and physical.bin, and a measured texture slot. The Python helper takes the separately built executable path. |
| pack_reference_set.py, verify_reference_sections.py | A matching original archive, the recorded stream manifest and exported model.json, sys.bin or physical buffer dumps. Packing also needs matching captured resource descriptors. Use the individual --help commands for the exact positional inputs. |
| verify_extended_package.py | A matching decoded index/packs.json, the original-format archive in the scratch game directory, a locally generated references/late-package-inputs-v1/single-record.bin, and the matching external SixNG CLI. The legacy late_vehicle_package.py, stock_loose_package.py and graph/leaf relocation helpers retain the original layout checks and control generation. |
| compare_native_pairs.py, compare_vehicle_tables.py, draw_texture_picks.py | Respectively, paired slot snapshots and a stock baseline, decoded SixNG metadata and a matching Vise vehicle catalog and snapshot, or local draw captures and texture-pick logs. These tools analyze existing inputs. |

## Build the standalone texture helper

This Cargo project is separate from the Studio encoder. It uses the pinned [OpenRage revision](https://github.com/ragetools/openrage/tree/5f5c0d5dd4e38c6938434a289377b9694ededafc) under its upstream license. See the [OpenRage MIT notice](../../compiler/OpenRage-LICENSE.txt).

~~~powershell
cargo build --locked --release --manifest-path research/historical/embed-color/Cargo.toml
~~~

Pass the resulting executable explicitly to reference_texture_trial.attach or put it alongside the normal texture encoder for the historical import script's --base-color-tools option. Keep built binaries out of Git.

## Optional local runner trials

Set VEHICLE_FORGE_RESEARCH_ROOT to a new scratch directory outside the checkout. The live harness checks the selected runner and game paths. Use your own authorized copy of the exact 1.0.2.1 title and the matching instrumented LARP and Vise builds. A normal public build may lack the expected trace events.

~~~text
<research root>/
  game/                         Separate writable test copy
  runner/game-dir.txt           Absolute path to the scratch game directory
  runner/bin/                   larp.exe, launch.ps1, plugins/, empty mods/stream/
  references/player-select.input
  references/stored-reference/
  references/models/
  index/                        Local packs.json and levels.json
  roundtrip/                    Locally prepared experimental compressed members
  evidence/                     Local baseline reports and generated output
  tools/                        Locally built trial vise-menu.asi, vise-vfs.asi,
                                  vehicle_runtime.asi and optional trace larp.exe
~~~

The harness expects the historical PowerShell launcher's $env:LARP_CACHE_DIR anchor and its runner input-script support. The launcher must use the scratch game's archives and scratch save/cache paths. Some trials replace plugins in that copy, stage loose fragments, write an experimental member to its archive, or stop and restart the scratch runner. Keep a backup of the scratch copy and close other game sessions. For the archive-writing trial helpers, set VEHICLE_FORGE_RESEARCH_STOCK_PACKS to the authorized original packs.rpf **outside** the scratch directory. That input is opened for reading. Standalone historical metadata controls take explicit stock and scratch paths.

Tools are resolved from PATH by default. Override with VEHICLE_FORGE_RESEARCH_CDB, VEHICLE_FORGE_RESEARCH_FFMPEG or VEHICLE_FORGE_RESEARCH_SIXNG. The capture modes need FFmpeg with gfxcapture, and native address and register observations require the matching title profile and a Windows debugger. Set VEHICLE_FORGE_RESEARCH_TRACE_RUNNER to override the optional instrumented runner. Logs and captures can contain machine paths and session data. Keep them local and review before sharing.

[Historical source patches](patches/) preserve the trace points and the old Vise preflight, drive sampling and inspection changes. Apply or port individual patches on separate runner and VISE source checkouts after reviewing context. The original snapshots varied between experiments, and the patches are not a patch series for current upstream. VISE portions retain the [upstream MIT notice](patches/VISE-LICENSE.txt). The runner patches retain their upstream GPL-3.0-or-later terms and the [runner license text](../../tools/runner-patches/LICENSE). Vehicle Forge's own restored code is under the [project GPL-3.0-only terms](../../LICENSE).

## Related public work

- [Skeleton, articulation and seating](https://github.com/zexrox/vehicle-forge/issues/13) and [collision fit](https://github.com/zexrox/vehicle-forge/issues/16) · Use the reference body, attachment and layout experiments to inform compatible native mappings. Full native damage remains a separate research goal.
- [Materials](https://github.com/zexrox/vehicle-forge/issues/11) and [native lamp states](https://github.com/zexrox/vehicle-forge/issues/14) · See the texture-slot experiments and draw-pick analysis.
- [Wheel and suspension behavior](https://github.com/zexrox/vehicle-forge/issues/15) · See the historic drive and wheel inspection patch.
- [Second donor profile](https://github.com/zexrox/vehicle-forge/issues/17) and [host qualification](https://github.com/zexrox/vise-forge/issues/9) · Use the reassembly, metadata and registry comparison tools with matching local inputs.
- [VFS failure recovery](https://github.com/zexrox/vise-forge/issues/6) · See the historical preflight and stream-observation patches.

The [Studio 22 native compatibility notes](native_compatibility_1021.md) preserve the transformation-mask diagnosis and observed layout. The notes report historical evidence. See the [release notes](../../docs/RELEASE.md) for the current accepted configuration.
