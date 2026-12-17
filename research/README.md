# Experimental research tools

These tools are separate from Studio compilation, startup assembly and the validated native pairing. They are intended for local, authorized offline research. Keep local inputs, generated fragments, captures and logs out of Git. The repository includes no game assets or private trial data.

| Tool | Purpose |
| --- | --- |
| `palette_fixtures.py` | Generate a synthetic coupe and nested wagon for orientation, wheel grouping and material experiments. Uses NumPy plus the optional trimesh and SciPy dependencies. |
| `compare_snapshots.py` | Compare complete local registry snapshots by model hash and type. Accepts the historical JSON shape with `profileMatched`, `layoutReadable`, `bansheePresent`, `readFailures`, and `vehicles` entries containing `hash` and `type`. A successful comparison represents exactly one added vehicle identity. It does not collect native memory or prove entry and driving. |
| `reference_body.py` | Historical rigid body fitting utility. Its Python API `prepare_body` accepts an original vehicle model, a caller-supplied wheel-mount mapping and explicit vertex and index budgets. It returns glTF structures and buffer bytes in memory for offline comparison. |
| `attachment_layout.py` | Inspect an already exported loose stored version 0x62 fragment using the layout from the reference attachment and damage-panel experiments. Reports page and LOD geometry counts and checks buffer bounds. Takes no archive and writes no resource. |
| `handling_observer.cpp` | Optional Vise SDK plugin that records model identity, position and velocity in the local Vise log while seated. Provides motion samples for comparative runs. It does not read live handling coefficients. |

From the repository root with the documented Python environment:

~~~powershell
.venv/Scripts/python -m pip install trimesh scipy
.venv/Scripts/python research/palette_fixtures.py path/to/new-fixture-folder
.venv/Scripts/python research/compare_snapshots.py baseline.json experiment.json --model forge_kestrel
.venv/Scripts/python research/attachment_layout.py path/to/local-attachment.zft
~~~

## Build the handling observer

Prepare the SDK headers using the [Vise Forge build instructions](https://github.com/zexrox/vise-forge/blob/vise-forge/docs/BUILD.md) and build the optional target separately in a Windows developer shell:

~~~powershell
$viseHeaders = (Resolve-Path ../vise-forge/sdk/include).Path
cmake -S research -B build/handling-observer -A x64 "-DVISE_INCLUDE_DIR=$viseHeaders"
cmake --build build/handling-observer --config Release
~~~

To opt in, place only the generated `handling_observer.asi` in the plugins folder of an authorized isolated Vise Forge session before launch. Stop the runner before adding or removing it. It makes no input, model request, seat change or entity modification. It does not replace any paired component. The log can identify models and in-game positions, so review it before sharing. This experimental target is outside the public gameplay acceptance.

## Historical tools still kept private

The following historical workflows are outside the public source tree. Their prerequisites are listed to explain what the experiments depended on and what a new implementation would need to replace.

| Historical tools | Inputs and dependencies that kept the workflow private |
| --- | --- |
| Reference replacement and playable-world harness (`stock_playable_world.py`, `run_fragment_name_trials.py`, `visual_geometry_marker.py`, `reference_surface.py`) | Stored donor ZFTs, matching decoded SixNG `model.json` exports, the trial runner with locally built Vise preflight plugins, and recorded player-selection inputs. The geometry fitting step is available separately in `reference_body.py`. |
| Batch damage-panel and attachment writer (`attachment_geometry_trial.py`) | A matching `levels.rpf` and decoded `levels.json` index with each attachment's name and ordered stream offsets, compressed sizes and decoded lengths. The public inspector works on an already exported loose resource and does not provide batch generation or native damage-panel validation. |
| Reference texture injection (`reference_texture_trial.py` and `embed-color.rs`) | A compatible stored donor fragment, its decoded drawable layout, a generated texture dictionary and the measured target shader slot. The production material compiler remains the path for independent add-ons. |
| Reference reassembly and metadata verification (`pack_reference_set.py`, `verify_reference_sections.py`, `verify_extended_package.py`) | Matching original archive streams, measured descriptors or a stream manifest, and independently decoded SixNG exports (system sections, buffer dumps or metadata records). The extended-package trial also depended on a private single-record donor fixture, a matching `packs.json` index and an external SixNG executable. |
| Paired registry and texture-capture analysis (`compare_native_pairs.py`, `compare_vehicle_tables.py`, `draw_texture_picks.py`) | Trial-specific before/after slot scans and native-call samples, decoded metadata and a matching Vise vehicle catalog, or native draw captures and shader reflection data, respectively. The public snapshot comparator reads complete snapshots and does not require the private capture harness. |

The supported SDK still compiles independent add-ons. Start new research with synthetic fixtures or authorized local inputs that you can provision independently.
