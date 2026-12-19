import unittest
from pathlib import Path
from glb_geometry import read_geometry_source
from light_assignments import resolve, fingerprint, apply_edits, custom_image
from native_materials import solid_png
from automotive import plan
import base64


class LightingEdits(unittest.TestCase):
    def setUp(self):
        self.doc,self.blob=read_geometry_source(Path(__file__).resolve().parents[1]/"examples/kestrel/kestrel.glb")
        self.edit=dict(role="daytime",mask="Solid",color=[1.,.5,.1],strength=3.)
        self.cfg=dict(lighting=dict(version=1,source=fingerprint(self.doc,self.blob),
                                    changes={"8:0":self.edit}))

    def test_isolated_variant(self):
        edits=resolve(self.doc,self.blob,self.cfg)
        rows=plan(self.doc)
        data=dict(materials=list(self.doc["materials"]),automotive=rows)
        original=len(rows)
        slots=apply_edits(data,edits,{},set(),{})
        self.assertEqual(list(slots),[(8,0)])
        self.assertEqual(set(slots[8,0].values()),{original})
        self.assertEqual(data["materials"][-1]["emissiveFactor"],self.edit["color"])
        self.assertEqual(data["materials"][-1]["extensions"]["KHR_materials_emissive_strength"]["emissiveStrength"],3.)
        self.assertEqual(self.cfg["lighting"]["source"],fingerprint(self.doc,self.blob))

    def test_exclude(self):
        self.edit.update(role="ignore")
        edits=resolve(self.doc,self.blob,self.cfg)
        slots={(8,0):{0:7},(17,0):{0:7}}
        apply_edits(dict(materials=[],automotive=[]),edits,slots,set(),{})
        self.assertEqual(slots,{(8,0):{},(17,0):{0:7}})

    def test_stale(self):
        with self.assertRaises(ValueError):resolve(self.doc,bytes(self.blob)+b"x",self.cfg)
        self.cfg["lighting"]["changes"]={"8:0:999999":self.edit}
        with self.assertRaises(ValueError):resolve(self.doc,self.blob,self.cfg)

    def test_mask(self):
        data=solid_png([32,32,32,255])
        self.assertEqual(custom_image(base64.b64encode(data).decode()),data)
        with self.assertRaises(ValueError):custom_image("../mask.png")

    def test_invalid(self):
        for strength in (float("nan"), -1, 101):
            self.edit["strength"]=strength
            with self.assertRaises(ValueError):resolve(self.doc,self.blob,self.cfg)
