# Experimental research tools

These tools are separate from Studio compilation, startup assembly and the validated native pairing. They are intended for local, authorized offline research. Keep local inputs, generated fragments, captures and logs out of Git. The repository includes no game assets or private trial data.

| Tool | Purpose |
| --- | --- |
| `palette_fixtures.py` | Generate a synthetic coupe and nested wagon for orientation, wheel grouping and material experiments. Uses NumPy plus the optional trimesh and SciPy dependencies. |
| `compare_snapshots.py` | Compare complete local registry snapshots by model hash and type. Accepts the historical JSON shape with `profileMatched`, `layoutReadable`, `bansheePresent`, `readFailures`, and `vehicles` entries containing `hash` and `type`. A successful comparison represents exactly one added vehicle identity. It does not collect native memory or prove entry and driving. |
| `reference_body.py` | Historical rigid body fitting utility. Its Python API `prepare_body` accepts an original vehicle model, a caller-supplied wheel-mount mapping and explicit vertex and index budgets. It returns glTF structures and buffer bytes in memory for offline comparison. |
| `attachment_layout.py` | Inspect an already exported loose stored version 0x62 fragment using the layout from the reference attachment and damage-panel experiments. Reports page and LOD geometry counts and checks buffer bounds. Takes no archive and writes no resource. |
| `occupant_pose_observer.cpp`, `occupant_pose_readback.py` | Read-only native occupant joint capture and exact source-space readback. See [occupant positioning research](OCCUPANT_POSITIONING.md). |
| `prepare_passenger_pose.py` | Generate local driver and passenger reference poses and fixed-grip samples from authorized resources using the optional SixNG reader. |
| `compare_occupant_animation.py`, `inspect_movenet_dependencies.py`, `trace_occupant_graph.js` | Experimental offline comparison and opt-in read-only runtime graph diagnostics for the documented title revision. |
| `occupant_mover_trial.py` | Isolated research-only subtree rotation experiment; native occupant heading did not follow the edited mover. |
| `handling_observer.cpp` | Optional Vise SDK plugin that records model identity, position and velocity in the local Vise log while seated. Provides motion samples for comparative runs. It does not read live handling coefficients. |

From the repository root with the documented Python environment:

~~~powershell
.venv/Scripts/python -m pip install trimesh scipy
.venv/Scripts/python research/palette_fixtures.py path/to/new-fixture-folder
.venv/Scripts/python research/compare_snapshots.py baseline.json experiment.json --model kiri_86_low_poly_model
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

## Build the occupant pose observer

Use the same SDK and CMake configuration as the handling observer. Build the optional `occupant_pose_observer` target, then load it only in an authorized isolated runner using the existing Vise plugin mechanism. It reports vehicle-local data in the local Vise log. Remove the optional plugin after closing the runner when the investigation is finished. Capture files are local and must not be committed. See [native occupant positioning research](OCCUPANT_POSITIONING.md) for the observed limitations.

## Restored historical experiments

The Series X 1.0.2.1 experiments and their supporting source are in [historical/](historical/README.md). These are separate tools with their own local inputs, optional research builds and runner requirements. The table in that guide maps each restored workflow to its prerequisites and the relevant public issues.

See the [historical transformation-mask findings](historical/native_compatibility_1021.md) for the failure analysis that informed the current preflight. Use the supported Studio pipeline for independent add-ons.
