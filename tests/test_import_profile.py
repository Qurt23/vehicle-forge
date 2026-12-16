import unittest
from project import detect_wheels, display_name


def scene(labels, direction=1):
    points = [(1,0,2), (-1,0,2), (1,0,-2), (-1,0,-2)]
    nodes = [dict(name="Wheel_"+label, translation=[x, y, z])
             for label,(x,y,z) in zip(labels,points)]
    root = dict(name="body", children=list(range(4)),
                rotation=[0,1,0,0] if direction<0 else [0,0,0,1])
    return dict(nodes=nodes+[root], scenes=[dict(nodes=[4])])


class ProfileTests(unittest.TestCase):
    def test_axes(self):
        for labels in ("FL FR BL BR", "LF RF LR RR", "FL FR RL RR"):
            for direction in (1,-1):
                result=detect_wheels(scene(labels.split(),direction))
                self.assertEqual(set(result["wheels"]),{"lf","rf","lr","rr"})
                self.assertEqual(result["orientation"][1],int(direction==1))

    def test_reject_ambiguous(self):
        self.assertFalse(detect_wheels(scene("FL FR FL RR".split())))
        self.assertFalse(detect_wheels(scene("FR FL RL RR".split())))

    def test_named_axles(self):
        from project import reversed_axles, turn_vehicle
        doc = scene("FL FR RL RR".split())
        for node, label in zip(doc["nodes"], ["Front L","Front R","Rear L","Rear R"]):
            node["name"] = "3DWheel " + label
        cfg = detect_wheels(doc)
        self.assertEqual(cfg["orientation"], [0,1,0,0])
        turn_vehicle(cfg)
        self.assertTrue(reversed_axles(cfg["wheels"]))
        turn_vehicle(cfg)
        self.assertFalse(reversed_axles(cfg["wheels"]))
        self.assertEqual(cfg["wheels"]["lf"]["node"], "3DWheel Front L")
        self.assertFalse(reversed_axles({}))

    def test_display(self):
        for name in ("Roadster","Example Roadster"):
            self.assertEqual(display_name(dict(name=name,manufacturer="Example")),
                             "Example Roadster")
