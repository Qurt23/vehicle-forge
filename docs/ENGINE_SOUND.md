# Engine sound from engine data

`engine_sound` gives an add-on its own engine sound without recordings. You describe the engine, the module calculates how it
sounds and writes one small JSON file. A player outside the game turns live telemetry into that sound. It is an experimental,
optional tool: the Studio, compiled packages and the vehicle runtime do not depend on it and do not change.

This is external playback. It does not author native game audio, so both criteria of "Custom vehicle audio" in the
[roadmap](../ROADMAP.md) stay open.

## Create a sound

Normal Studio setup requires no audio build, plugin, additional tools or sound files. Studio has no switch for this experiment.
Native donor audio continues unchanged, including when a sound is missing or unsupported.

For offline synthesis, activate a Python environment with the existing NumPy and mmh3 dependencies. The optional build
requires CMake 3.20+ and a C++20 compiler. In an x64 Windows developer shell run

~~~powershell
cmake -S . -B build/runtime -A x64 -DENGINE_SOUND=ON
cmake --build build/runtime --config Release
ctest --test-dir build/runtime -C Release --output-on-failure
~~~

For Linux omit `-A x64` and pass `-DCMAKE_BUILD_TYPE=Release`. Live playback requires Windows.

Use a separate JSON request with the installed add-on's exact `model` and a `config.engine` object, or edit a copy of the
project. Keep sound files outside the installation. Studio does not author these fields or bundle this external sound in the
vehicle package. Cylinders, displacement and redline are required. The output lists estimates for omitted engine data
and for gear ratios, limiter, start and RPM scale. A sample request follows.

~~~json
{
  "model": "my_car",
  "config": {
    "engine": {
      "cylinders": 8,
      "displacement_l": 5.0,
      "redline_rpm": 7400,
      "layout": "v",
      "torque_nm": 560,
      "exhaust": "sport"
    }
  }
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
python -m engine_sound create my_car.json my_car.sound.json
python -m engine_sound preview my_car.sound.json my_car.wav
~~~

`create` accepts a project JSON file or an exported `.vehicle` archive and takes up to a minute. It refuses a sound that clips,
has a hole in the rev range, or misses the stated torque by more than about 15 % once everything is tuned. `preview` writes a WAV with start, idle, revs, a pull with a gear
change, a lift and the overrun. No game is needed for either.

## Isolated playback experiment

**The verified six-component player excludes additional plugins.** Never add this module to a normal runner, original
installation or approved profile. The experiment requires a separate, explicitly authorized development host and a matching
external VISE SDK. If those are unavailable, stop at offline preview. Leave the normal startup checks in place.

1. For a development build only, repeat the CMake configuration with `-DVISE_INCLUDE_DIR=<path-to-matching-headers>`,
   build and rerun CTest. This adds a synthetic host test on Windows. The SDK and plugin binaries are excluded from the source ZIP.
2. Select a fresh, writable folder in the workspace, separate from the runner. Use that profile's generated `catalog.json`.
   Create the car list and include one or more sound files in the same order for both commands.

~~~powershell
python -m engine_sound cars <folder> my_car.sound.json --catalog <catalog.json>
~~~

3. In the approved test copy only, use the matching `vehicle_engine_telemetry.asi` with the host's supported plugin workflow.
   Set `VEHICLE_FORGE_ENGINE_TELEMETRY` to the absolute folder for that process only. Start the isolated game.
4. Start the external player with the game process ID.

~~~powershell
python -m engine_sound play <pid> <folder> my_car.sound.json --catalog <catalog.json>
~~~

The CLI checks model IDs and hashes against the supplied catalog at startup. Up to 256 distinct installed add-ons are
supported by the list. Unknown, duplicate or stale selections fail before playback. The player processes just the selected
car being driven. It clears queued audio when switching vehicles or leaving a car. No native audio files are replaced.
Outputs require unused filenames. After installing, updating or removing vehicles, stop the test and regenerate the list
in a fresh folder against the current catalog. The catalog is a selection filter and does not authorize a plugin or game.

To stop, close the player or quit the game normally. Remove only the test module, session variable and generated files
from the isolated setup after shutdown. The local CSV grows during a session and may be discarded afterward.
It contains process-relative telemetry and timestamps. No keyboard states are saved.

### Pause menu

The VISE headers document no call that tells whether the pause menu is open, and the player does not guess with an undocumented
one. It is silent as long as the menu **may** be open:

- Silence starts at once with Escape, with a lost focus, when the game timer stops, and when speed and RPM of a moving car stop
  changing.
- Sound returns when the car is driven: it accelerates by at least 2 m/s² for 0.4 s, or its speed or RPM climbs while the throttle
  key is held, or the engine is started, or the player gets into the car.

So after a menu or Alt+Tab the engine stays silent until you accelerate. With a gamepad or a remapped key, which the telemetry
does not see, gentle acceleration is not enough. Two cases remain open: a menu opened by another key or a
gamepad while the car **stands** cannot be seen if the game timer goes on, and a car that rolls down a steep hill behind a menu
that does not stop the game can bring the sound back.

### Isolated game test

Use only the authorized development environment described above. Include two installed add-ons and a stock vehicle as a control.

1. Compare normal donor audio and the optional overlay. Confirm stock vehicles never trigger the overlay.
2. Before driving, open the newest `engine-telemetry-*.csv` in the folder. In the car, the fourth column must be the vehicle ID and
   the last one must follow the RPM. If not, stop: the plugin does not fit this setup.
3. Check in this order: engine start, idle, pull through the gears, lift, braking to a stop.
4. While driving, press Escape, release it and wait ten seconds in the menu; walk through the menu with W and S; close it. It must
   be silent until you accelerate. Repeat with Alt+Tab and with the menu opened by a gamepad.
5. Switch cars and check that each has its own sound. Leave the car and quit. Verify silence and inspect the dropout count.
6. Remove the plugin file, the log folder and the environment variable.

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
- `control.py` fills in what the game does not report. Rows arrive about every 60 ms and contain speed, RPM and engine state.
  Gear changes, load and the throttle of an unobserved control are **estimates**.
- `telemetry.cpp` only reads. It calls game timer, player, vehicle, speed, engine state and RPM natives of title 1.0.2.1.

## Evidence and limits

| Claim | Evidence |
| --- | --- |
| Synthesis, engine data, control layer, file checks | Offline, `tests/test_engine_sound.py`. Windows and Linux workflows include these checks |
| Silence in the pause menu | Offline, with made-up telemetry of a frozen game and of a game that goes on |
| Telemetry plugin life cycle and rows | Offline, **local only**: the `engine_telemetry` test with a synthetic host. Public CI cannot build it, because the native headers are external inputs |
| Generic telemetry plugin and this player in the game | **Not tested** |
| Linux | Synthesis testing is configured. Playback needs Windows |

- The external player samples W, S and Space in memory only for a focused game and fresh selected vehicle. Gamepad or remapped controls rely on estimated load.
- The RPM scale of a donor is learned while driving, so the first pull to the limiter can be pitched too low or too high.
- Only the car driven by the local player is heard, always from behind and without surroundings.
- The simulation approximates the described engine. It does not import GTA V audio.
