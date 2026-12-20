import unittest
from pathlib import Path
import numpy as np
from glb_geometry import read_geometry_source
from vehicle_lighting import detect, bindings, joint_name, partition


def fixture(name="Headlight", shared=False, mirror=False, regions=None, led=False, fit=False, shift=0.):
    points = np.array([[-.9,.45,-2],[-.7,.45,-2],[-.8,.55,-2]],"<f4")
    if shared:
        points = np.concatenate((points, points*[-1,1,1])).astype("<f4")
    body = np.array([[-1,0,-2],[1,1,2],[0,.5,0]],"<f4")
    nodes = [{"mesh":0},{"mesh":1}]
    if mirror:
        nodes.append({"mesh":1,"scale":[-1,1,1]})
    if shift:
        for node in nodes:
            node["translation"]=[shift,0,0]
    doc = dict(nodes=nodes, scenes=[dict(nodes=list(range(len(nodes))))],
               materials=[dict(name=name,emissiveFactor=[1,0,0])],
               meshes=[dict(primitives=[dict(attributes=dict(POSITION=0))]),
                       dict(primitives=[dict(attributes=dict(POSITION=1),material=0)])],
               accessors=[dict(count=len(v),type="VEC3",componentType=5126,bufferView=i)
                          for i,v in enumerate((body,points))],
               bufferViews=[dict(buffer=0,byteLength=body.nbytes),
                            dict(buffer=0,byteOffset=body.nbytes,byteLength=points.nbytes)])
    if led:
        from automotive import plan
        from native_materials import white_led_slots
        doc["materials"][0]["emissiveFactor"] = [1,1,1]
        front = {}
        lamps = detect(doc,body.tobytes()+points.tobytes(),dict(orientation=[0,0,0,1]),front_emitters=front)
        return white_led_slots(doc,plan(doc),lamps,{},front)
    if fit:
        from vehicle_lighting import fit_emitters
        regions={}
        data=body.tobytes()+points.tobytes()
        cfg=dict(orientation=[0,0,0,1])
        midline=[]
        lamps=detect(doc,data,cfg,regions=regions,midline=midline)
        if shift:
            from light_assignments import manual_bindings
            edits={k:((int(k.split(":")[0]),0),0,ids,{"role":"low"}) for k,ids in regions.items()}
            manual_bindings(doc,data,cfg,edits,lamps,regions,midline[0])
        fit_emitters(doc,data,cfg,lamps,regions)
        return lamps
    return detect(doc,body.tobytes()+points.tobytes(),dict(orientation=[0,0,0,1]),regions=regions)


class LightingTests(unittest.TestCase):
    def test_projected_centroid_mirrored_instances(self):
        lamps=fixture(mirror=True,fit=True)
        for key,x in (("1:0:0",-.8),("2:0:0",.8)):
            np.testing.assert_allclose(lamps[key]["position"],[x,.45+.1/3,-2])
            self.assertAlmostEqual(lamps[key]["aim"],0.)
            self.assertEqual(joint_name(lamps[key]),"headlight_l" if x<0 else "headlight_r")

    def test_edited_lamps_follow_translated_vehicle_midline(self):
        lamps=fixture(mirror=True,fit=True,shift=5.)
        self.assertEqual({joint_name(l) for l in lamps.values()},{"headlight_l","headlight_r"})
        self.assertAlmostEqual(lamps["1:0:0"]["position"][0],4.2)

    def test_unnamed_white_front_led(self):
        for shared, mirror in ((False,False),(True,False),(False,True)):
            self.assertEqual(fixture("",shared,mirror,led=True), {0})

    def test_separate_instances(self):
        regions={}
        lamps=fixture(mirror=True,regions=regions)
        self.assertEqual({joint_name(l) for l in lamps.values()},{"headlight_l","headlight_r"})
        self.assertEqual(bindings(lamps,[dict(role="matte")],[dict(name="headlight_l")],regions)[1,0][0],"headlight_l")

    def test_combined(self):
        regions={}
        lamps=fixture(shared=True,regions=regions)
        self.assertEqual({l["side"] for l in lamps.values()},{"left","right"})
        mapping=bindings(lamps,[dict(role="matte")],[dict(name="headlight_"+s) for s in "lr"],regions)
        self.assertEqual(partition(list(range(6)),mapping[1,0],"chassis"),
                         {"headlight_l":[0,1,2],"headlight_r":[3,4,5]})
        with self.assertRaises(ValueError):
            partition([0,1,5],mapping[1,0],"chassis")

    def test_asymmetric(self):
        lamps=fixture("Indicator")
        self.assertEqual([joint_name(l) for l in lamps.values()],["indicator_lf"])

    def test_decorative(self):
        for name in ("Ambient light","Reflector","Neon trim","Brake disc"):
            self.assertFalse(fixture(name))

    def test_ambiguous(self):
        for name in ("","Rear Light","Headlight indicator"):
            self.assertEqual([l["role"] for l in fixture(name).values()],["review"])

    def test_no_lights(self):
        self.assertFalse(bindings({},[],[],{}))

    def test_glass_cover(self):
        regions={}
        lamps=fixture(regions=regions)
        self.assertFalse(bindings(lamps,[dict(role="glass")],[dict(name="headlight_l")],regions))
        result=bindings(lamps,[dict(role="glass")],[dict(name="headlight_l_glass")],regions)
        self.assertEqual(set(result[1,0].values()),{"headlight_l_glass"})

    def test_preflight_invalid_cover_parent(self):
        from vehicle_lighting import check_lamp_sections
        with self.assertRaisesRegex(ValueError,"cover parent"):
            check_lamp_sections(b"",0,0,[1],[("chassis",65535,0),("headlight_l_glass",0,1)])

    def test_panel_fixture(self):
        path=Path(__file__).resolve().parents[1]/"tests/fixtures/panel_vehicle/panel_vehicle.glb"
        lamps=detect(*read_geometry_source(path),dict(orientation=[0,0,0,1]))
        self.assertEqual(sorted(joint_name(l) for l in lamps.values()),
                         ["headlight_l","headlight_r","taillight_l","taillight_r"])
