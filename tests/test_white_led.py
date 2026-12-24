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

    def test_shared_front_and_rear(self):
        from native_materials import front_variants
        from vehicle_lighting import partition
        row=dict(name="Shared",role="light",emission=[1,1,1],notes=[])
        data=dict(materials=[{}],automotive=[row])
        regions={"0:0:0": (0,"left",[0,1,2])}
        self.assertFalse(front_variants(data,regions,{"Shared":"light"},set()))
        white=set()
        slots=front_variants(data,regions,{},white)
        self.assertEqual(white,{1})
        self.assertEqual(partition([0,1,2,3,4,5],slots[0,0],0),{1:[0,1,2],0:[3,4,5]})

    def test_bilateral_atlas_uses_geometry_as_emission_mask(self):
        from native_materials import front_variants
        mat = dict(pbrMetallicRoughness=dict(baseColorTexture=dict(index=2)))
        data = dict(materials=[mat], automotive=[dict(name="", role="chrome", emission=[0]*3, notes=[])])
        regions = {"0:0:1": (0, "left", [1,2,3]), "0:0:2": (0, "right", [4,5,6])}
        slots = front_variants(data, regions, {}, set())
        self.assertEqual(slots[0,0], dict.fromkeys(range(1,7), 1))
        self.assertTrue(data["automotive"][1]["ledIslands"])
        self.assertFalse(data["automotive"][1].get("ledAtlas"))
        variant = data["materials"][1]
        self.assertEqual(variant["pbrMetallicRoughness"], mat["pbrMetallicRoughness"])
        self.assertEqual(variant["emissiveFactor"], [1]*3)
        self.assertNotIn("emissiveTexture", variant)
        self.assertNotIn("emissiveFactor", mat)

    def test_mixed_emission_atlas_qualifies_only_neutral_front_island(self):
        from unittest.mock import patch
        from io import BytesIO
        import numpy as np
        from PIL import Image
        from light_assignments import filter_emissive_regions
        from native_materials import front_variants
        image = Image.new("RGBA",(32,32),(255,95,0,255))
        image.paste((140,143,145,128),(0,0,16,16))
        data = BytesIO()
        image.save(data,"PNG")
        mat = dict(emissiveFactor=[.7]*3,emissiveTexture=dict(index=0))
        doc = dict(nodes=[dict(mesh=0)],meshes=[dict(primitives=[{}])],materials=[mat])
        rows = [dict(name="shared",role="light",emission=[.7]*3,notes=[])]
        uv = np.array([[.05,.05],[.35,.05],[.05,.35],[.55,.05],[.85,.05],[.55,.35]])
        regions = {"0:0:0":(0,"left",[0,1,2]),"0:0:3":(0,"right",[3,4,5])}
        white = {0}
        with patch("light_assignments.mapped_texture",return_value=data.getvalue()), \
             patch("glb_geometry.primitive_streams",return_value=(None,None,None,{"TEXCOORD_0":uv})), \
             patch("light_assignments.triangles",return_value=np.arange(6).reshape(-1,3)):
            filter_emissive_regions(None,doc,None,rows,regions,white,{})
        self.assertEqual(regions,{"0:0:0":(0,"left",[0,1,2],True)})
        self.assertEqual(white,set())
        appearance=dict(materials=[mat],automotive=rows)
        variants=front_variants(appearance,regions,{},white)
        self.assertEqual(variants,{(0,0):{0:1,1:1,2:1}})
        self.assertTrue(appearance["automotive"][1]["neutralEmission"])
        self.assertEqual(appearance["materials"][0],mat)
        self.assertEqual(white,{1})

    def test_dedicated_neutral_drl_and_reverse_variants(self):
        from native_materials import front_variants
        mat=dict(emissiveFactor=[.7]*3,extensions={"KHR_materials_emissive_strength":{"emissiveStrength":3.}})
        rows=[dict(name="shared",role="light",emission=[2.1]*3,notes=[])]
        appearance=dict(materials=[mat],automotive=rows)
        regions={"0:0:0":(0,"left",[0,1,2],True,"daytime"),"1:0:0":(0,"right",[0,1,2],True,"reverse")}
        white=set()
        slots=front_variants(appearance,regions,{},white)
        self.assertEqual(set(slots[0,0].values()),{1})
        self.assertEqual(set(slots[1,0].values()),{2})
        self.assertEqual(appearance["materials"][1]["extensions"]["KHR_materials_emissive_strength"]["emissiveStrength"],10.)
        self.assertEqual(appearance["materials"][2],mat)
        self.assertEqual(white,{1,2})

    def test_led_mask(self):
        from native_materials import led_mask
        from PIL import Image
        from io import BytesIO
        for color, expected in [([210,210,210],255),([235,180,140],0),([60,60,60],0)]:
            with Image.open(BytesIO(led_mask(solid_png(color+[255])))) as im:
                self.assertEqual(im.getpixel((0,0)),(expected,)*3)
