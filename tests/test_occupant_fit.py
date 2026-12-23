"""Source dummies, measured cushions and conservative native seat fallback."""
import json
import unittest

import numpy as np

from occupant_fit import automatic_seats
from seat_group import anchor_offsets


def scene(track=1.6, span=2.8):
    nodes, wheels, mounts = [], {}, []
    for key in ("lf","rf","lr","rr"):
        x = -.5 if key[0]=="l" else .5
        y = .5 if key[1]=="f" else -.5
        name = "wheel_"+key
        nodes.append(dict(name=name))
        wheels[key] = dict(node=name,point=[x*1.6,0,-y*2.8])
        mounts.append(dict(bone=name,centre=[x*track,y*span,0]))
    bones = [
        dict(index=i,name=name,parent=0 if i else None,pivot=pivot)
        for i,(name,pivot) in enumerate((
            ("root",[0,0,0]),
            ("seat_dside_f",[-.4,0,.1]), ("seat_base_lf",[-.4,0,0]),
            ("seat_pside_f",[.4,0,.1]), ("seat_base_rf",[.4,0,0]),
            ("steeringwheel",[-.4,.33,.41]),
        ))
    ]
    doc = dict(nodes=nodes,scenes=[dict(nodes=list(range(4)))],meshes=[])
    cfg = dict(wheels=wheels,orientation=[0,0,0,1],wheel_source="imported")
    ref = dict(wheel_mounts=mounts,drawable=dict(skeleton=bones))
    return doc,cfg,ref


def add(doc, **node):
    doc["scenes"][0]["nodes"].append(len(doc["nodes"]))
    doc["nodes"].append(node)


def geometry(doc, name, points):
    data = np.asarray(points,dtype="<f4").tobytes()
    doc["bufferViews"] = [dict(buffer=0,byteLength=len(data))]
    doc["accessors"] = [dict(type="VEC3",componentType=5126,count=len(points),bufferView=0)]
    doc["meshes"] = [dict(primitives=[dict(attributes={"POSITION":0})])]
    add(doc,name=name,mesh=0)
    return data


class AutomaticSeats(unittest.TestCase):
    def test_dummy_under_rotated_parent_and_anisotropic_vehicle_fit(self):
        for track,span in ((1.6,2.8),(1.8,3.2)):
            doc,cfg,ref = scene(track,span)
            add(doc,rotation=[0,1,0,0],translation=[0,.03,.02],children=[5,6])
            doc["nodes"].extend([dict(name="seat_dside_f",translation=[.36,.1,.15]),
                                 dict(name="seat_pside_f",translation=[-.4,.1,.07])])
            for mode in ("native","imported"):
                cfg["wheel_source"] = mode
                seats,log = automatic_seats(doc,b"",cfg,ref)
                self.assertEqual(log["warnings"],[])
                self.assertEqual(log["drivingSide"],"left")
                np.testing.assert_allclose(seats["left"]["position"],[-.36,.13,-.13])
                offsets = anchor_offsets(doc,dict(cfg,seat_preview=seats),ref)
                np.testing.assert_allclose(offsets["left"],[.4-.36*track/1.6,.13*span/2.8,.13*track/1.6-.1],atol=1.e-10)
                np.testing.assert_allclose(offsets["right"],[.4*track/1.6-.4,.05*span/2.8,.13*track/1.6-.1],atol=1.e-10)
                self.assertNotIn("seat_preview",cfg)
                json.dumps(log,allow_nan=False)

    def test_measured_cabin_supports_large_valid_shift_without_clamping(self):
        doc,cfg,ref = scene()
        bind = [[1,0,0,-.4],[0,1,0,.31],[0,0,1,.44]]
        add(doc,name="renamed",extras=dict(sourceJoint=20012,pivot=[-.4,.44,-.31],bindMatrix=bind))
        seats,log = automatic_seats(doc,b"",cfg,ref,steering=[-.4,.6,.73])
        self.assertAlmostEqual(log["limits"]["left"],.7)
        self.assertEqual(log["limits"]["steering"],log["limits"]["left"])
        self.assertEqual(log["sides"]["left"]["method"],"joint")
        np.testing.assert_allclose(log["sides"]["left"]["seatToWheel"],[0,.29,.29])
        np.testing.assert_allclose(seats["left"]["position"],[-.4,.44,-.31])
        bind[1][3] = .9
        seats,log = automatic_seats(doc,b"",cfg,ref)
        self.assertEqual(seats,{})
        self.assertTrue(any("malformed" in warning for warning in log["warnings"]))

    def test_stale_preview_and_legacy_enabled_edit(self):
        doc,cfg,ref = scene()
        add(doc,name="seat_dside_f",translation=[-.4,.25,.02])
        edit = dict(position=[-.35,.25,.03],yaw=5.,confidence="Source seat joint")
        cfg["seat_preview"] = {"left":edit}
        seats,log = automatic_seats(doc,b"",cfg,ref)
        self.assertEqual(log["sides"]["left"]["method"],"joint")
        np.testing.assert_allclose(seats["left"]["position"],[-.4,.25,.02])
        for enabled,confidence in ((True,"Source seat joint"),(True,"Manual"),(False,"Manual")):
            cfg["apply_seat_anchors"] = enabled
            edit["confidence"] = confidence
            seats,log = automatic_seats(doc,b"",cfg,ref)
            self.assertEqual(seats["left"],edit)
            self.assertEqual(log["sides"]["left"]["method"],"manual")
            self.assertNotIn("left",log["limits"])

    def test_estimate_from_cushion_excludes_backrest_and_rear_row(self):
        points = [[x,.18,z] for x in np.linspace(-.6,-.2,9) for z in np.linspace(-.2,.2,9)]
        points.extend([[x,.74,.2] for x in np.linspace(-.6,-.2,9)])
        for label in ("Front Seat","Rear Seat","Seat Belt"):
            doc,cfg,ref = scene()
            data = geometry(doc,label,points)
            seats,log = automatic_seats(doc,data,cfg,ref)
            if label=="Front Seat":
                self.assertEqual(log["sides"]["left"]["method"],"cushion")
                np.testing.assert_allclose(seats["left"]["position"],[-.4,.18,0])
            else:
                self.assertEqual(seats,{})

    def test_no_guess_without_enclosing_geometry_or_an_unambiguous_marker(self):
        doc,cfg,ref = scene()
        cfg["seat_preview"] = dict(left=dict(position=[-.4,0,0],confidence="Estimated · body bounds"))
        steering = [-.4,.43,.51]
        seats,log = automatic_seats(doc,b"",cfg,ref,steering=steering)
        self.assertEqual(seats,{})
        self.assertIn("steering",log["limits"])
        data = geometry(doc,"Cabin",[[-.4,0,-.1],[-.4,.9,-.1]])
        seats,log = automatic_seats(doc,data,cfg,ref,steering=steering)
        self.assertEqual(log["sides"]["left"]["method"],"steeringEstimate")
        np.testing.assert_allclose(seats["left"]["position"],[-.4,.2,-.1])
        for x in (-.39,-.43):
            add(doc,name="seat_dside_f",translation=[x,.17,0])
        seats,log = automatic_seats(doc,data,cfg,ref,steering=steering)
        self.assertEqual(seats,{})
        self.assertTrue(any("ambiguous" in warning for warning in log["warnings"]))

    def test_reject_incompatible_layout_or_steering_reach(self):
        doc,cfg,ref = scene()
        add(doc,name="seat_dside_f",translation=[-.4,.22,0])
        for steering in ([.4,.33,.41],[-.4,-.01,.41],[-.4,.33,.15]):
            seats,log = automatic_seats(doc,b"",cfg,ref,steering=steering)
            self.assertEqual(seats,{})
            self.assertNotIn("left",log["limits"])
        ref["drawable"]["skeleton"][2]["parent"] = 1
        seats,log = automatic_seats(doc,b"",cfg,ref)
        self.assertEqual(seats,{})
        self.assertTrue(any("sibling leaves" in warning for warning in log["warnings"]))
