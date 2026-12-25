# Engine sound from engine data

`engine_sound` gives an add-on its own engine sound without recordings. You describe the engine, the module calculates how it
sounds and writes one small JSON file. A player outside the game turns live telemetry into that sound. It is an experimental,
optional tool: the Studio, compiled packages and the vehicle runtime do not depend on it and do not change.

This is external playback. It does not author native game audio, so both criteria of "Custom vehicle audio" in the
[roadmap](../ROADMAP.md) stay open.

## Create a sound

Build the synthesis library once. The option is off by default, so runner builds are unaffected.

~~~powershell
cmake -S . -B build/runtime -A x64 -DENGINE_SOUND=ON -DVISE_INCLUDE_DIR=../vise-forge/sdk/include
cmake --build build/runtime --config Release
~~~

Add the engine to `config` of the project file. Three fields are required; everything else is estimated, and the result names
what was estimated.

~~~json
"engine": {
  "cylinders": 8,
  "displacement_l": 5.0,
  "redline_rpm": 7400,
  "layout": "v",
  "torque_nm": 560,
  "exhaust": "sport"
}
~~~

| Field | Values |
| --- | --- |
| `cylinders`, `layout` | `inline` 3, 4, 5, 6; `flat` 4, 6; `v` 6, 8, 10, 12; `v-flat-plane` 8 |
| `displacement_l` | 0.6 to 9 |
| `redline_rpm` | 4000 to 10500 |
| `idle_rpm` | 450 to 1600 |
| `torque_nm` | 50 to 1600, the peak torque |
| `aspiration` | `naturally_aspirated` or `turbocharged` |
| `boost_bar` | 0.1 to 2.8, turbocharged engines only |
| `engine_position` | `front`, `mid`, `rear` |
| `exhaust` | `road`, `sport`, `race` |

~~~powershell
.venv/Scripts/python -m engine_sound create my_car.vehicle my_car.sound.json
.venv/Scripts/python -m engine_sound preview my_car.sound.json my_car.wav
~~~

`create` accepts a project JSON file or an exported `.vehicle` archive and takes up to a minute. It refuses a sound that clips,
has a hole in the rev range, or cannot reach the stated torque. `preview` writes a WAV with start, idle, revs, a pull with a gear
change, a lift and the overrun. No game is needed for either.

## Hear it in the game (experimental)

1. Install `vehicle_engine_telemetry.asi` from `build/runtime/Release` as a plugin of your runner.
2. List the cars: `python -m engine_sound cars <folder> my_car.sound.json`
3. Start the runner with the environment variable `VEHICLE_FORGE_ENGINE_TELEMETRY` set to that folder.
4. Start the player: `python -m engine_sound play <game process ID> <folder> my_car.sound.json`

The player ends with the game. It is silent while the game is paused or in the background. To roll back, remove the plugin; no
other file was changed.

The donor engine remains audible underneath. This module does not mute it.

## How it works

~~~text
engine data -> design.py -> sound file -> player.py -> synth.py -> enginesynth.cpp -> Windows audio
                                             ^
game -> telemetry.cpp -> CSV -> control.py --+
~~~

- `native/enginesynth.cpp` calculates cylinder pressure, valve flow, and pressure waves in the intake and exhaust pipes, and
  what reaches a listener behind the car. Turbocharger, starter motor, limiter and exhaust pops are part of the model.
- `design.py` starts from one of three templates, which were tuned against measurements of recorded engines; the repository
  contains no recording. It scales the template to the engine, then runs the engine to find its idle, torque and
  loudness. All cars end at the same loudness.
- `control.py` fills in what the game does not report. Rows arrive about every 60 ms and contain speed, RPM, engine state and two
  keys, but no gear and no load. Gear changes, load and the throttle of an unlogged control are therefore **estimates**.
- `telemetry.cpp` only reads. It calls game timer, player, vehicle, speed, engine state and RPM natives of title 1.0.2.1.

## Evidence and limits

| Claim | Evidence |
| --- | --- |
| Synthesis, engine data, control layer, file checks | Offline, `tests/test_engine_sound.py` |
| Telemetry plugin life cycle and rows | Offline, against a synthetic host |
| Generic telemetry plugin and this player in the game | **Not tested** |
| Linux | The library is written to build there; **not tested**. Playback needs Windows |

- The telemetry logs the keys W, S and Space. A gamepad or remapped key is not seen, and the load is estimated from acceleration.
- The RPM scale of a donor is learned while driving, so the first pull to the limiter can be pitched too low or too high.
- Only the car driven by the local player is heard, always from behind and without surroundings.
- The sound is a plausible engine of the described type. It is not a copy of a particular car.
