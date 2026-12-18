import unittest

from native_materials import neutral_map, solid_png, white_led_slots


class WhiteLedTests(unittest.TestCase):
    def slots(self, label, emission=(1,1,1), overrides=None):
        rows = [dict(name="Light", role="light", emission=emission)]
        lamps = {"0:0:0":dict(material=0, label=label)}
        return white_led_slots({"nodes":[]}, rows, lamps, overrides or {})

    def test_front_emitters(self):
        for label in ("Daylight_Light_0", "DRL", "Headlight_light", "Daytime Running Light"):
            self.assertEqual(self.slots(label), {0})

    def test_preserve_other_lights(self):
        for label in ("Tail_light", "Headlight_indicator", "Cluster", "DRL blue", "Light"):
            self.assertFalse(self.slots(label))
        self.assertFalse(self.slots("Headlight", (1,.3,0)))
        self.assertFalse(self.slots("DRL", overrides={"Light":"light"}))

    def test_map_chroma(self):
        self.assertTrue(neutral_map(solid_png([120,120,120,255])))
        self.assertFalse(neutral_map(solid_png([255,30,0,255])))
