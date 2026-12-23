"""Panel selection, fit and encoding using only the original panel fixture."""
import json
from pathlib import Path
import struct
import unittest
from unittest.mock import patch

import complex_drawable as drawable
from glb_geometry import read_geometry_source
from panels import JOINTS, alignment, assignments, section_owners
from position_buffer import encode_positions, position_bounds


EXAMPLE = Path(__file__).resolve().parents[1]/"tests/fixtures/panel_vehicle"


class PanelTests(unittest.TestCase):
    def setUp(self):
        self.cfg = json.loads((EXAMPLE/"panel_vehicle.vehicle").read_bytes())["config"]
        self.cfg["panels"] = {
            "door_left": [{"node": "DoorLeft"}], "door_right": [{"node": "DoorRight"}],
            "hood": [{"node": "Hood", "primitive": 0}], "trunk": [{"node": "Deck", "primitive": 0}],
        }
        self.doc, self.data = read_geometry_source(EXAMPLE/"panel_vehicle.glb")
        # Identity fit with synthetic mount centres in target coordinates.
        skeleton = [dict(name=name, index=i) for i, name in enumerate(["chassis", *JOINTS.values()])]
        mounts = []
        for corner, wheel in self.cfg["wheels"].items():
            node = next(n for n in self.doc["nodes"] if n["name"] == wheel["node"])
            x, y, z = node["translation"]
            mounts.append(dict(bone="wheel_"+corner, centre=[x,-z,y]))
        self.ref = dict(drawable=dict(skeleton=skeleton), wheel_mounts=mounts)

    def compile_parts(self, grid=0):
        sections = {}
        items = list(drawable.parts(self.doc, self.data, self.cfg, self.ref, grid,
                                    panel_sections=sections))
        return items, sections

    def test_panel_fixture_owners_and_hinge_edges(self):
        pivots = dict(hood=(0,.605,.84), trunk=(0,-.865,.82),
                      door_left=(-.81,.61,.67), door_right=(.81,.61,.67))
        for grid in (0, .025, .08):
            items, sections = self.compile_parts(grid)
            self.assertEqual(len(items), 15)
            self.assertEqual(sections, {"hood":[1], "trunk":[2], "door_left":[5], "door_right":[10]})
            owners = section_owners(sections, len(items))
            for i, (vertices, _, _, _, joint, _) in enumerate(items):
                role = owners.get(i)
                name = self.ref["drawable"]["skeleton"][joint]["name"]
                self.assertEqual(name, JOINTS.get(role,"chassis"))
                if role:
                    lo, hi = zip(*[(min(col),max(col)) for col in zip(*vertices)])
                    gap, edge = alignment(role, pivots[role], [(lo,hi)])
                    self.assertLess(max(gap,edge), 1e-5)

    def test_without_assignments_keeps_previous_bindings(self):
        self.cfg.pop("panels")
        items, sections = self.compile_parts()
        self.assertEqual(sections, {})
        self.assertTrue(all(item[4] == 0 for item in items))

    def test_zero_track_is_a_fit_error(self):
        for node in self.doc["nodes"]:
            if node.get("name","").startswith("Wheel"):
                node["translation"][0] = 0
        with self.assertRaisesRegex(ValueError,"nonzero track"):
            self.compile_parts()

    def test_nested_instance_does_not_bind_other_users_of_mesh(self):
        # Two instances of the hood with the same material and mesh index.
        self.doc["nodes"].append(dict(name="Fixed",mesh=1))
        self.doc["nodes"][0]["children"] = [len(self.doc["nodes"])-1]
        self.cfg["panels"] = {"hood":[{"node":"Fixed","primitive":0}]}
        items, sections = self.compile_parts()
        self.assertEqual(sections, {"hood":[1]})
        self.assertEqual([i for i,item in enumerate(items) if item[4]], [1])

    def test_guide_does_not_renumber_source_primitives(self):
        self.doc["meshes"][1]["primitives"].insert(0,dict(mode=1))
        with patch("glb_geometry._read_source",return_value=(self.doc,self.data)):
            self.doc, self.data = read_geometry_source(None)
        with self.assertRaisesRegex(ValueError,"no surface primitive 0"):
            self.compile_parts()
        self.cfg["panels"]["hood"][0]["primitive"] = 1
        self.assertEqual(self.compile_parts()[1]["hood"],[1])

    def test_lod_keeps_separate_panel_faces_and_tiny_fixed_trim(self):
        original = drawable.primitive_streams
        hood = self.doc["meshes"][1]["primitives"][0]
        trim = self.doc["meshes"][0]["primitives"][0]
        outer = [(0,0,0), (1,0,0), (0,1,0)]
        inner = [(x,y,.001) for x,y,z in outer]
        def layers(doc, data, prim):
            if prim is hood:
                return (outer + inner, [(0,0,1)]*3 + [(0,0,-1)]*3, None,
                        {"TEXCOORD_0": [(0,0),(1,0),(0,1), (1,1),(0,1),(1,0)]}, [0,1,2,3,5,4])
            if prim is trim:
                return ([(0,0,0),(.001,0,0),(0,.001,0)], [(0,0,1)]*3, None, {}, [0,1,2])
            return original(doc,data,prim)
        with patch.object(drawable, "primitive_streams", side_effect=layers):
            source, owners = self.compile_parts()
            self.assertEqual(len(source[0][0]), 3)
            self.assertEqual(len(source[1][0]), 6)
            for grid in (.025, .08):
                items, sections = self.compile_parts(grid)
                self.assertEqual(sections, owners)
                self.assertEqual(items[:2], source[:2])

    def test_multiple_sections_keep_their_owner(self):
        original = drawable.primitive_streams
        hood = self.doc["meshes"][1]["primitives"][0]
        def split(doc, data, prim):
            *streams, ix = original(doc,data,prim)
            if prim is hood:
                ix = ix[:3]*21846
            return (*streams,ix)
        with patch.object(drawable,"primitive_streams",side_effect=split):
            items, sections = self.compile_parts()
        self.assertEqual(sections["hood"],[1,2])
        self.assertEqual(items[1][4],items[2][4])
        self.assertEqual(sections["trunk"],[3])
        self.assertNotEqual(items[3][4],items[2][4])
        self.assertEqual(items[4][4],0)

    def test_lamp_and_led_splits_precede_panel_numbering(self):
        from import_reference_vehicle import source_keys
        hood = self.doc["meshes"][1]["primitives"][0]
        self.doc["meshes"][1]["_source_primitives"] = [2]
        self.cfg["panels"]["hood"][0]["primitive"] = 2
        node = next(i for i,n in enumerate(self.doc["nodes"]) if n["name"] == "Hood")
        self.ref["drawable"]["skeleton"].append(dict(name="taillight_l",index=5))
        original = drawable.primitive_streams

        def surfaces(doc, data, prim):
            if prim is not hood:
                return original(doc, data, prim)
            return ([(i,0,0) for i in range(9)], [(0,1,0)]*9, None, {}, list(range(9)))

        lights = source_keys(self.doc, {(node,0):dict.fromkeys(range(3),"taillight_l")})
        leds = source_keys(self.doc, {(node,0):dict.fromkeys(range(3,6),100)})
        sections = {}
        with patch.object(drawable, "primitive_streams", side_effect=surfaces):
            items = list(drawable.parts(self.doc, self.data, self.cfg, self.ref, 0,
                                        lights, leds, panel_sections=sections))
        self.assertEqual(items[1][4], 5)
        self.assertEqual(items[2][5], 100)
        self.assertEqual(sections["hood"], [2,3])
        self.assertEqual(sections["trunk"], [4])

    def test_placement_modes_keep_mesh_and_instance_distinct(self):
        meshes = drawable.scene_instances(self.doc,self.cfg,self.ref)
        nodes = drawable.scene_instances(self.doc,self.cfg,self.ref,with_nodes=True)
        tagged = drawable.scene_instances(self.doc,self.cfg,self.ref,with_node=True)
        self.assertEqual([entry[:3] for entry in tagged], meshes)
        self.assertEqual([entry[3] for entry in tagged], [entry[0] for entry in nodes])
        for mesh, _, _, node in tagged:
            self.assertEqual(self.doc["nodes"][node]["mesh"], mesh)

    def test_sub_grid_trim_stays_with_a_surviving_panel(self):
        mesh = self.doc["meshes"][1]
        trim = dict(mesh["primitives"][0])
        mesh["primitives"].append(trim)
        self.cfg["panels"]["hood"] = [{"node":"Hood"}]
        original = drawable.primitive_streams

        def tiny(doc, data, prim):
            if prim is trim:
                return ([(0,0,0),(.001,0,0),(0,.001,0)], [(0,0,1)]*3, None, {}, [0,1,2])
            return original(doc,data,prim)

        with patch.object(drawable,"primitive_streams",side_effect=tiny):
            items,sections = self.compile_parts(.08)
        self.assertEqual(sections["hood"],[1,2])
        self.assertEqual(items[1][4],items[2][4])
        self.assertEqual(len(items[2][0]),3)

    def test_invalid_selections(self):
        nodes,_ = drawable.scene_nodes(self.doc,self.cfg)
        for invalid in (None, {"roof":[{"node":"Hood"}]}, {"hood":[]},
                        {"hood":[{"node":"Hood","primitive":True}]},
                        {"hood":[{"node":"Hood","primitive":-1}]},
                        {"hood":[{"node":"missing"}]}, {"hood":[{"node":"HubFrontLeft"}]},
                        {"hood":[{"node":"Deck"}],"trunk":[{"node":"Deck","primitive":0}]}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                assignments(self.doc,{"panels":invalid},nodes)
        with self.assertRaisesRegex(ValueError,"ambiguous"):
            assignments(self.doc,self.cfg,nodes+nodes)

    def test_missing_joint_or_collapsed_panel(self):
        with self.assertRaisesRegex(ValueError,"hood .*disappeared"):
            self.compile_parts(100)
        self.ref["drawable"]["skeleton"].pop()
        with self.assertRaisesRegex(ValueError,"trunk needs joint boot_mesh"):
            self.compile_parts()

    def test_wrong_side_wrong_end_and_detached(self):
        boxes = [((.7,-1,.2),(.9,.5,.8))]
        for role, pivot in [("door_left",(-.8,.5,.3)), ("door_right",(.8,-.9,.3)),
                            ("hood",(.8,.5,.7)), ("trunk",(.8,.5,3.))]:
            with self.subTest(role=role), self.assertRaisesRegex(ValueError,role):
                alignment(role,pivot,boxes)

    def test_disconnected_sections_do_not_hide_a_gap(self):
        boxes = [((-3.,0.,0.),(-2.,1.,.2)), ((2.,0.,0.),(3.,1.,.2))]
        with self.assertRaisesRegex(ValueError,"hood hinge"):
            alignment("hood",(0.,0.,.1),boxes)

    def test_invalid_section_map(self):
        for sections in ({}, {"hood":[]}, {"hood":[False]}, {"hood":[4]}, {"hood":[-1]},
                         {"hood":[1],"trunk":[1]}, {"bonnet":[0]}):
            with self.subTest(sections=sections), self.assertRaises(ValueError):
                section_owners(sections,4)

    def test_read_packed_positions_for_each_axis(self):
        for axis in range(3):
            hi = [2.,3.,4.]
            hi[axis] = .1
            quant, packed = encode_positions([(-1.,-1.,-1.),hi])
            buf = struct.pack("<I",64 << 8) + bytes(92) + quant + packed
            lo, actual = position_bounds(buf,0,len(buf),2)
            self.assertEqual(lo,[-1.]*3)
            for a,b in zip(hi,actual):
                self.assertAlmostEqual(a,b,places=5)
            with self.assertRaisesRegex(ValueError,"position stream"):
                position_bounds(buf,0,len(buf)-1,2)
