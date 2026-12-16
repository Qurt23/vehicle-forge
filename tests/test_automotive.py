import unittest

from automotive import classify, plan, relative_parts
from surface_frame import normals, tangents


class Conversion(unittest.TestCase):
    def test_strong_physical_signals(self):
        for name in ["X9","Glass","Lamp"]:
            m={"name":name,"pbrMetallicRoughness":{"metallicFactor":.95,"roughnessFactor":.06}}
            self.assertEqual(classify(m)["role"],"chrome")
            m["extensions"]={"KHR_materials_clearcoat":{"clearcoatFactor":.7}}
            self.assertEqual(classify(m)["role"],"clearcoat")
            m["alphaMode"]="BLEND"
            self.assertEqual(classify(m)["shader"],"fa9cc069")

    def test_emission(self):
        m={"name":"stripe","pbrMetallicRoughness":{"baseColorFactor":[1,0,0,1],"metallicFactor":0}}
        self.assertEqual(classify(m)["role"],"accent")
        m.update(emissiveFactor=[1,0,0],extensions={"KHR_materials_emissive_strength":{"emissiveStrength":3}})
        self.assertEqual(classify(m)["emission"],[3,0,0])
        self.assertEqual(classify(m)["shader"],"5a693bbe")
        self.assertEqual(plan({"materials":[m]},{"stripe":"accent"})[0]["shader"],"412da645")
        with self.assertRaises(ValueError):
            plan({"materials":[m,m]},{"stripe":"accent"})

    def test_texture_excludes_constant_profile(self):
        p={"baseColorFactor":[0,0,0,1],"metallicFactor":0,"roughnessFactor":.11}
        m={"pbrMetallicRoughness":p}
        self.assertEqual(relative_parts([classify(m)]),{0:65})
        m["normalTexture"]={"index":0,"texCoord":1}
        self.assertFalse(relative_parts([classify(m)]))
        self.assertTrue(classify(m)["notes"])
        p["roughnessFactor"]=float("nan")
        with self.assertRaises(ValueError):
            classify(m)

    def test_colour_and_linear_packing(self):
        from io import BytesIO
        from PIL import Image
        from material_pixels import bake
        from native_materials import solid_png
        src=solid_png([255,120,40,200])
        linear=bake(src,[.5,.25],linear_rg=True)
        self.assertEqual(Image.open(BytesIO(linear)).getpixel((0,0)),(20,30,0,255))
        tinted=bake(src,[.5,1,1,.5])
        self.assertEqual(Image.open(BytesIO(tinted)).getpixel((0,0)),(188,120,40,100))

    def test_palette_selection(self):
        from automotive import graphite_profile
        source={"pbrMetallicRoughness":{"baseColorFactor":[.019,.019,.019,1],
                                         "metallicFactor":.3,"roughnessFactor":.35}}
        profile=graphite_profile([classify({}),classify(source)])
        self.assertEqual(profile["material_indices"],[1])
        source["pbrMetallicRoughness"]["baseColorFactor"]=[.8,.1,.2,1]
        self.assertIsNone(graphite_profile([classify(source)]))

    def test_uv_frames(self):
        pts=[(0,0,0),(1,0,0),(0,1,0)]
        ix=[0,1,2]
        ns=normals(pts,ix)
        self.assertEqual(ns,[(0,0,1)]*3)
        for sign in (-1,1):
            uv=[(0,0),(1,0),(0,sign)]
            self.assertEqual(list(tangents(pts,ns,uv,ix)),[(1,0,0,sign)]*3)
        self.assertEqual(len(list(tangents(pts,ns,[(0,0)]*3,ix))),3)


if __name__=="__main__":
    unittest.main()
