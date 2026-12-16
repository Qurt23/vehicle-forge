import tempfile
import unittest
from pathlib import Path
from handling_trial import summarize


class DrivingSamples(unittest.TestCase):
    def measure(self, axis):
        with tempfile.TemporaryDirectory() as work:
            folder=Path(work)
            (folder/"studio-session.check").write_text("1")
            (folder/"studio-session.check.results").write_text("1 1 1")
            (folder/"studio-session.log").write_text("")
            lines=[]
            for i,speed in enumerate([0,10,7,5,2,0]):
                pos=[0,0,0]
                pos[axis]=i
                lines.append(f"drive t={i/4} seated=1 car={pos[0]},{pos[1]},{pos[2]} ped=0,0,0 speed={speed} heading=0")
            (folder/"vise.log").write_text("\n".join(lines))
            return summarize(folder)

    def test_vertical_motion_is_not_braking(self):
        self.assertNotIn("deceleration_8_to_3_seconds",self.measure(2))

    def test_interpolate_same_speed_range(self):
        self.assertEqual(self.measure(1)["deceleration_8_to_3_seconds"],0.5)
        self.assertEqual(self.measure(1)["acceleration_1_to_8_seconds"],0.175)
