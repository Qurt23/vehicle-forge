"""Source selectors must reach native diffuse, including pre-existing projects."""
from io import BytesIO
import unittest

from PIL import Image
from automotive import plan, graphite_profile
from gta5_paint import resolve_paint
from material_pixels import bake
from native_materials import solid_png, srgb


def scene(indices, *layers):
    materials = []
    for layer in layers:
        vector = dict(x="2", y=str(layer), z=str(layer), w="0")
        extras = dict(sourceShader="vehicle_mesh", vectors=dict(matDiffuseColor=vector))
        materials.append(dict(name="paint", extras=extras, pbrMetallicRoughness={}))
    return dict(asset=dict(generator="Vehicle Forge"), materials=materials,
                extras=dict(sourceModel="fixture", colorVariations=[dict(indices=indices),dict(indices=[134]*6)]))


class PaintConversion(unittest.TestCase):
    def test_legacy_and_enhanced_swatches_survive_native_factor_bake(self):
        for index, rgb in [(134,"FFFFFF"),(36,"802800"),(98,"3D3023")]:
            doc = scene([index], 1)
            resolve_paint(doc)
            resolve_paint(doc)
            row, = plan(doc)
            self.assertEqual(row["sourcePaint"],dict(variation=0,channel=0,index=index,srgb=rgb))
            self.assertEqual(bytes(map(srgb,row["linear"][:3])), bytes.fromhex(rgb))
            tinted = bake(solid_png([255,255,255,123]), row["linear"])
            self.assertEqual(Image.open(BytesIO(tinted)).getpixel((0,0)), (*bytes.fromhex(rgb),123))
            self.assertIsNone(graphite_profile([row]))

    def test_all_supported_channels_and_unpainted_layer(self):
        indices=[36,98,28,156,0,41]
        doc = scene(indices, 1,2,3,4,5,6,7)
        resolve_paint(doc)
        rows = plan(doc)
        self.assertNotIn("sourcePaint", rows[4])
        self.assertEqual([r["sourcePaint"]["index"] for r in rows if "sourcePaint" in r], indices)

    def test_no_guessing_or_recolouring_explicit_inputs(self):
        for indices in ([],[120],[161],[-1],[True],["36"]):
            doc=scene(indices,1)
            resolve_paint(doc)
            self.assertNotIn("baseColorFactor",doc["materials"][0]["pbrMetallicRoughness"])
        doc = scene([36],1,1,1,1)
        a,b,c,d = doc["materials"]
        a["pbrMetallicRoughness"]["baseColorFactor"]=[.2,.3,.4,.5]
        b["emissiveFactor"]=[1,1,1]
        c["extras"]["vectors"]["matDiffuseColor"]["z"]="2"
        d["extras"]["sourceShader"]="other"
        resolve_paint(doc)
        self.assertTrue(all("sourcePaint" not in row for row in plan(doc)))
        self.assertEqual(plan(doc)[0]["linear"],[.2,.3,.4,.5])
        doc = scene([36],1)
        doc["asset"]["generator"]="independent glTF"
        resolve_paint(doc)
        self.assertNotIn("sourcePaint",plan(doc)[0])
