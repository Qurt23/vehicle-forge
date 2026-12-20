import unittest
from pathlib import Path
from glb_geometry import read_geometry_source
from light_assignments import resolve, fingerprint, apply_edits, custom_image
from native_materials import solid_png
from automotive import plan
import base64


class LightingEdits(unittest.TestCase):
    def setUp(self):
        self.doc,self.blob=read_geometry_source(Path(__file__).resolve().parents[1]/"tests/fixtures/panel_vehicle/panel_vehicle.glb")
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
        path=Path(__file__).resolve().parents[1]/"tests/fixtures/panel_vehicle/panel_vehicle.vehicle"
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

    def test_rear_atlas_selects_vertical_chips_not_long_housing(self):
        from unittest.mock import patch
        from io import BytesIO
        from PIL import Image
        from light_assignments import rear_assignments
        image=Image.new("RGB",(3,1))
        image.putdata([(190,190,190),(85,85,85),(255,155,0)])
        data=BytesIO()
        image.save(data,"PNG")
        doc=dict(nodes=[dict(mesh=0)],meshes=[dict(primitives=[{}])],materials=[
            dict(pbrMetallicRoughness=dict(baseColorTexture=dict(index=0))),
            dict(pbrMetallicRoughness=dict(baseColorFactor=[1,0,0,.4]))])
        rows=[dict(name="",role="chrome"),dict(name="lens",role="glass")]
        parts={"0:0:99":(1,[],[99],.25,.56,.98,.12,.1,False)}
        uv=[]
        for i,x in enumerate((.2,.8,.2,.8,.2,.8)):
            start=3*i
            uv.extend([((i//2+.5)/3,.5)]*3)
            parts[f"0:0:{start}"]=(0,[],list(range(start,start+3)),x,.56,.97,
                                    .003 if i<2 else .13,.022,True)
        with patch("light_assignments.mapped_texture",return_value=data.getvalue()), \
             patch("glb_geometry.primitive_streams",return_value=(None,None,None,{"TEXCOORD_0":uv})):
            hits=rear_assignments(None,doc,None,rows,parts,{})
        self.assertEqual(set(hits),{"0:0:0","0:0:3"})
        self.assertEqual(hits["0:0:0"][3]["mask"],"Solid")

    def test_static_tail_binding_preserves_anchors_and_manual_overrides(self):
        from light_assignments import surface_bindings
        anchors={(1,0):{0:"taillight_l",1:"taillight_r",2:"brakelight_l",3:"taillight_l_glass"}}
        edits={str(i):((1,0),0,[i],{"role":"tail"}) for i in range(4)}
        result=surface_bindings(anchors,edits,{"1":edits["1"]})
        self.assertEqual(result[(1,0)],{1:"taillight_r",2:"brakelight_l",3:"taillight_l_glass"})
        self.assertEqual(anchors[1,0][0],"taillight_l")
