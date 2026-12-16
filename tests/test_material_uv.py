import math
import unittest
from complex_drawable import material_uv


class MaterialUV(unittest.TestCase):
    def test_scale_rotate_offset(self):
        ref = {"extensions": {"KHR_texture_transform": {
            "scale": [50, 20], "offset": [3, 5], "rotation": math.pi/2, "texCoord": 1}}}
        source = {"TEXCOORD_1": [(1, 2)]}
        out = material_uv({"pbrMetallicRoughness": {"baseColorTexture": ref},
                           "normalTexture": ref}, source)
        self.assertAlmostEqual(out["TEXCOORD_0"][0][0], -37)
        self.assertAlmostEqual(out["TEXCOORD_0"][0][1], 55)
        self.assertNotIn("TEXCOORD_0", source)

    def test_conflict(self):
        with self.assertRaisesRegex(ValueError, "Separate sampler"):
            material_uv({"emissiveTexture": {"index": 1},
                         "normalTexture": {"index": 2, "texCoord": 1}}, {})

    def test_missing_channel(self):
        with self.assertRaisesRegex(ValueError, "missing TEXCOORD_0"):
            material_uv({"normalTexture": {"index": 0}}, {})
