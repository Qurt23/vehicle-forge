import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine_sound import __main__ as command
from engine_sound.control import DT, Control, Row, Upshift
from engine_sound.design import LAYOUTS, LEVELS, SCHEMA, create, draft, hold, inspect, load, loudness, read_engine
from engine_sound.player import FROZEN_MS, Gate, Log, parse
from engine_sound.synth import BLOCK, RATE, Engine, library_path

FOUR = dict(cylinders=4, layout="inline", displacement_l=1.6, redline_rpm=7600, torque_nm=149, idle_rpm=850,
            aspiration="naturally_aspirated", engine_position="front", exhaust="road")
EIGHT = dict(cylinders=8, displacement_l=5.0, redline_rpm=7400, torque_nm=560, exhaust="sport")
try:
    library_path()
    BUILT = True
except FileNotFoundError:
    BUILT = False
needs_library = unittest.skipUnless(BUILT, "the engine_synth target is not built")


def drive(control, seconds, ms, speed, rpm, throttle=0.0, brake=False, on=True):
    """Feed rows every 60 ms as the game does; rpm and speed may be functions of time. Returns the inputs of every block."""
    out = []
    for i in range(round(seconds / DT)):
        t = i // 6 * 0.06
        value = lambda x: x(t) if callable(x) else x
        control.observe(Row(ms + i // 6 * 60, value(speed), value(rpm) if on else 0.0, on, throttle, brake))
        out.append(control.block())
    return out


class EngineData(unittest.TestCase):
    def test_estimates_are_named(self):
        engine, estimated = read_engine(EIGHT)
        self.assertEqual(engine["layout"], "v")
        self.assertEqual(estimated, ["layout", "aspiration", "engine_position", "idle_rpm"])
        self.assertEqual(read_engine(FOUR)[1], [])

    def test_bad_data_is_refused(self):
        for change in (dict(cylinders=7), dict(cylinders=4.0), dict(cylinders=True), dict(redline_rpm="fast"), dict(redline_rpm=float("nan")),
                       dict(displacement_l=None), dict(torque_nm=9000), dict(exhaust="loud"), dict(boost_bar=1.0), dict(colour="red")):
            with self.subTest(change), self.assertRaises(ValueError):
                read_engine({**FOUR, **change})
        with self.assertRaises(ValueError):
            read_engine([])

    def test_layouts_fire_every_cylinder_once_in_two_turns(self):
        for (count, layout), (order, gaps, banks) in LAYOUTS.items():
            with self.subTest(count=count, layout=layout):
                self.assertEqual(sorted(order), list(range(1, count + 1)))
                self.assertEqual(sum(gaps[i % len(gaps)] for i in range(count)), 720)
                self.assertEqual(len(banks), count)

    def test_sound_file_round_trip_and_tampering(self):
        with tempfile.TemporaryDirectory() as folder:
            path, sound = Path(folder) / "car.json", draft("test_car", FOUR)
            path.write_text(json.dumps(sound), "utf-8")
            self.assertEqual(load(path), json.loads(json.dumps(sound)))
            for keys, value in ((("schema",), "other/1"), (("model",), "other_car"), (("physics", "bore"), 9), (("physics", "unknown"), 1),
                                (("rpm_map",), [[1, 1]]), (("transmission", "gears"), [1, 2]), (("listener",), [0, 0]),
                                (("engine", "banks"), [0, 9, 0, 0]), (("limiter", "hz"), None), (("start",), {})):
                broken = copy.deepcopy(sound)
                place = broken
                for key in keys[:-1]:
                    place = place[key]
                place[keys[-1]] = value
                path.write_text(json.dumps(broken), "utf-8")
                with self.subTest(keys), self.assertRaises(ValueError):
                    load(path)

    def test_project_and_archive(self):
        project = dict(model="test_car", config=dict(engine=FOUR))
        with tempfile.TemporaryDirectory() as folder:
            plain, archive = Path(folder) / "project.json", Path(folder) / "car.vehicle"
            plain.write_text(json.dumps(project), "utf-8")
            with zipfile.ZipFile(archive, "w") as stream:
                stream.writestr("vehicle.json", json.dumps(project))
            self.assertEqual(command.project_engine(plain), ("test_car", FOUR))
            self.assertEqual(command.project_engine(archive), ("test_car", FOUR))
            plain.write_text(json.dumps(dict(model="test_car", config={})), "utf-8")
            with contextlib.redirect_stderr(io.StringIO()) as errors:
                self.assertEqual(command.main(["create", str(plain), str(Path(folder) / "out.json")]), 1)
            self.assertIn("config.engine", errors.getvalue())

    def test_loudness_of_a_reference_tone(self):
        tone = np.sin(2 * np.pi * 997 * np.arange(2 * RATE) / RATE)[:, None] * [1, 0]
        self.assertAlmostEqual(loudness(tone), -3.01, delta=0.1)
        self.assertEqual(loudness(np.zeros((RATE, 2))), -70)


class Driving(unittest.TestCase):
    def setUp(self):
        self.sound = draft("test_car", FOUR)
        self.idle, self.red = self.sound["engine"]["idle_rpm"], self.sound["engine"]["redline_rpm"]
        self.control = Control(self.sound)

    def test_starter_turns_from_the_key_press_until_the_engine_runs(self):
        waiting = drive(self.control, 1.2, 1000, 0, 0, throttle=1.0, on=False)
        self.assertFalse(waiting[5]["starter"])
        self.assertTrue(all(block["starter"] and not block["on"] for block in waiting[30:]))
        running = drive(self.control, 4.0, 2200, 0, 950)
        self.assertTrue(running[0]["on"])
        self.assertFalse(running[15]["starter"])
        self.assertGreater(max(block["rpm"] for block in running), self.idle + 300)
        self.assertAlmostEqual(running[-1]["rpm"], self.idle, delta=0.03 * self.idle)

    def test_starter_gives_up_and_a_running_engine_is_not_started(self):
        waiting = drive(self.control, 2.5, 1000, 0, 0, throttle=1.0, on=False)
        self.assertFalse(waiting[-1]["starter"])
        self.control.reset()
        self.assertFalse(any(block["starter"] for block in drive(self.control, 1.0, 9000, 60, 3000, throttle=1.0)))

    def test_standing_car_does_not_pull(self):
        drive(self.control, 2.0, 1000, 0, 950)
        held = drive(self.control, 1.5, 3000, 0, 950, throttle=1.0)
        self.assertLess(max(block["throttle"] for block in held), 0.02)

    def test_pitch_has_no_steps_between_rows(self):
        blocks = drive(self.control, 3.0, 1000, lambda t: 40 + 10 * t, lambda t: 2000 + 500 * t, throttle=1.0)
        change = np.diff([block["rpm"] for block in blocks[60:]])
        self.assertGreater(change.min(), 0)
        self.assertLess(change.max(), 3 * np.median(change))

    def test_locked_wheels_do_not_drop_the_engine_to_idle(self):
        drive(self.control, 1.5, 1000, 150, 5000, throttle=1.0)
        braking = drive(self.control, 1.5, 2500, lambda t: 150 - 45 * t, 950, brake=True)
        self.assertGreater(braking[60]["rpm"], 2.5 * self.idle)
        self.assertLess(max(block["throttle"] for block in braking[20:]), 0.8)

    def test_upshift_is_found_once(self):
        shift, found = Upshift(), []
        for i in range(30):
            found.append(shift.step(Row(1000 + 60 * i, 80 + i * 0.3, 5000 + 40 * i if i < 15 else 3600 + 30 * i, True, 1.0, False)))
        self.assertEqual(found.index(True), 15)
        self.assertEqual(sum(found), 1)
        cut = [block["cut"] for block in drive(self.control, 0.6, 1000, 80, lambda t: 5500 if t < 0.3 else 3900, throttle=1.0)]
        self.assertGreater(max(cut), 0)

    def test_throttle_without_a_logged_pedal(self):
        coasting = drive(self.control, 1.5, 1000, 80, 3000)
        self.assertLess(coasting[-1]["throttle"], 0.02)
        pulling = drive(self.control, 1.5, 2500, lambda t: 80 + 12 * t, lambda t: 3000 + 450 * t)
        self.assertGreater(pulling[-1]["throttle"], 0.5)


class Playback(unittest.TestCase):
    ROW = "1000,500,70.0,test_car,1,1,0,3400"

    def test_rows(self):
        self.assertEqual(parse(self.ROW, 1010, "test_car"), Row(500, 70.0, 3400.0, True, 1.0, False))
        self.assertEqual(parse("1000,500,0,test_car,0,0,0,-1", 1010, "test_car").rpm, 0)
        for line, now in ((self.ROW, 1180), (self.ROW, 999), (self.ROW.replace("test_car", "other"), 1010), (self.ROW + ",1", 1010),
                          (self.ROW.replace("3400", "nan"), 1010), (self.ROW.replace("3400", "50"), 1010), (self.ROW.replace("70.0", "-1"), 1010),
                          (self.ROW.replace(",1,1,0,", ",2,1,0,"), 1010), ("", 1010)):
            with self.subTest(line=line, now=now):
                self.assertIsNone(parse(line, now, "test_car"))

    def test_gate(self):
        gate, row = Gate(), lambda ms: Row(ms, 50.0, 3000.0, True, 1.0, False)
        opened = [gate.step(now, row(now), True) for now in range(1000, 1200, 20)]
        self.assertFalse(opened[0])
        self.assertTrue(opened[-1])
        self.assertFalse(gate.step(1220, row(1220), False))
        after = {now: gate.step(now, row(now), True) for now in range(1240, 1600, 20)}
        self.assertFalse(any(value for now, value in after.items() if now < 1380))
        self.assertTrue(after[1580])
        paused = [gate.step(now, row(1580), True) for now in range(1600, 1600 + 2 * FROZEN_MS, 20)]
        self.assertFalse(paused[-1])
        self.assertFalse(gate.step(2000, None, True))

    def test_log_returns_only_complete_lines_of_this_process(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Log(folder, 42)
            self.assertEqual(log.line(1000), "")
            (Path(folder) / "engine-telemetry-7-1.csv").write_text("other\nother\n", "ascii")
            (Path(folder) / "engine-telemetry-42-1.csv").write_text("first\nsecond\nthi", "ascii", newline="\n")
            self.assertEqual(log.line(1500), "")
            self.assertEqual(log.line(2000), "second")


@needs_library
class Synthesis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sound = create("test_car", FOUR)

    def test_created_sound_is_even_and_repeatable(self):
        self.assertEqual(self.sound["schema"], SCHEMA)
        self.assertEqual(inspect(self.sound), [])
        for name, level in LEVELS.items():
            self.assertAlmostEqual(self.sound["levels_lufs"][name], level, delta=3)
        first, second = (hold(Engine(self.sound), 4000, 1.0, 20, 0) for _ in range(2))
        np.testing.assert_array_equal(first, second)

    def test_pitch_follows_the_firing_frequency(self):
        for rpm in (3000, 5400):
            samples = hold(Engine(self.sound), rpm, 1.0, 150, 50).mean(1)
            power = abs(np.fft.rfft(samples * np.hanning(len(samples)))) ** 2
            hertz = np.fft.rfftfreq(len(samples), 1 / RATE)
            half, near = rpm / 120, (hertz > 20) & (hertz < 2000)
            distance = abs(hertz / half - np.rint(hertz / half)) * half
            self.assertGreater(power[near & (distance < 3)].sum(), 0.6 * power[near].sum())

    def test_stated_torque_is_reached(self):
        engine = Engine(self.sound)
        hold(engine, 0.72 * FOUR["redline_rpm"], 1.0)
        self.assertAlmostEqual(engine.state["torque"] / FOUR["torque_nm"], 1.1, delta=0.12)

    def test_silence_when_off_and_finite_at_the_edges(self):
        engine = Engine(self.sound)
        quiet = np.concatenate([engine.step(0, 0, False) for _ in range(80)])
        self.assertEqual(abs(quiet[-BLOCK:]).max(), 0)
        for rpm, throttle, on, options in ((99999, 5, True, {}), (0, 1, True, {}), (7600, 1, True, dict(cut=1.0)), (250, 0, False, dict(starter=True))):
            samples = np.concatenate([engine.step(rpm, throttle, on, **options) for _ in range(30)])
            self.assertTrue(np.isfinite(samples).all())
            self.assertLessEqual(abs(samples).max(), 1)

    def test_impossible_torque_is_refused(self):
        with self.assertRaisesRegex(ValueError, "cannot reach"):
            create("test_car", {**FOUR, "torque_nm": 400})

    def test_faster_than_real_time(self):
        import time
        engine = Engine(self.sound)
        engine.step(5000, 1, True)
        spent = []
        for _ in range(200):
            begin = time.perf_counter()
            engine.step(5000, 1, True)
            spent.append(time.perf_counter() - begin)
        self.assertLess(np.median(spent), DT / 2)

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            sound, wav = Path(folder) / "car.json", Path(folder) / "car.wav"
            sound.write_text(json.dumps(self.sound), "utf-8")
            self.assertEqual(command.main(["preview", str(sound), str(wav)]), 0)
            self.assertGreater(wav.stat().st_size, 10 * RATE * 4)
            self.assertEqual(command.main(["cars", folder, str(sound)]), 0)
            self.assertEqual((Path(folder) / "cars.txt").read_text("ascii"), f"{self.sound['model_hash']} test_car\n")


if __name__ == "__main__":
    unittest.main()
