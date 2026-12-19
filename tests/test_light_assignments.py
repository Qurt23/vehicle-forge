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


class RearRegions(unittest.TestCase):
    def test_isolate_red_and_high_center_from_other_lamps(self):
        from light_assignments import rear_assignments
        colors=([1,0,0],[1,.5,0],[1,1,1],[1,.01,0])
        doc=dict(materials=[dict(emissiveFactor=c) for c in colors])
        rows=[dict(name=str(i),role="light") for i in range(4)]
        parts={str(i)+":0:0":(i,[],[0,1,2],x,y,.94,.18,.03,False)
               for i,(x,y) in enumerate(((.2,.54),(.24,.54),(.3,.54),(.5,.8)))}
        hits=rear_assignments(None,doc,None,rows,parts,{})
        self.assertEqual({k:v[3]["role"] for k,v in hits.items()},
                         {"0:0:0":"tail","3:0:0":"brake"})
        self.assertFalse(rear_assignments(None,doc,None,rows,parts,{"0":"light","3":"light"}))

    def test_rear_islands_do_not_alias_cluster_or_front(self):
        from light_assignments import resolve_auto
        import json
        path=Path(__file__).resolve().parents[1]/"examples/kestrel/kestrel.vehicle"
        cfg=json.loads(path.read_bytes())["config"]
        source=path.with_suffix(".glb")
        doc,blob=read_geometry_source(source)
        rear={}
        resolve_auto(source,doc,blob,cfg,plan(doc),rear)
        self.assertTrue(rear)
        seen=set()
        for pair,idx,ids,item in rear.values():
            self.assertEqual(item["role"],"tail")
            vertices={(pair,v) for v in ids}
            self.assertTrue(seen.isdisjoint(vertices))
            seen.update(vertices)
