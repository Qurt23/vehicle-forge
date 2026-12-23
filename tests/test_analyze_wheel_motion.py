"""Synthetic observer traces. No native capture files or game data required."""
import json
import unittest

import numpy as np

from analyze_wheel_motion import analyze


def sample(ms, travel, angle, steer=0., body=0., vehicle="one"):
    drawn = dict(chassis=[0.,0.,body],steeringwheel=[0.,steer,body])
    for corner in ("lf","rf","lr","rr"):
        yaw = body + (steer/2 if corner[1]=="f" else 0.)
        drawn["caliper_"+corner] = [0.,.04,yaw]
        signed = -angle if corner[0]=="l" else angle
        drawn["wheel_"+corner] = [(signed+np.pi)%(2*np.pi)-np.pi,.04,yaw]
    row = dict(ms=ms,vehicle=vehicle,drawn=drawn,steer=steer,
               previous=None if travel is None else [0,-travel,0])
    return "[INFO] [wheel-motion] "+json.dumps(row)


class ObserverMotion(unittest.TestCase):
    def test_world_heading_steering_camber_wrap_reverse_and_stop(self):
        lines = [sample(0,None,3.,0.,.2),sample(50,.06,3.2,.3,.4),
                 *[sample(t,0.,3.2,.6,.5) for t in (100,150,200,250,300)],
                 sample(350,-.06,3.,0.,.1)]
        vehicle = analyze(lines,max_omega=6.)["vehicles"]["one"]
        self.assertAlmostEqual(vehicle["steeringSwingDeg"],np.degrees(.6),places=3)
        for corner,data in vehicle["corners"].items():
            left = corner.startswith("l")
            self.assertAlmostEqual(data["forward"]["rad"],.2 if left else -.2)
            self.assertAlmostEqual(data["reverse"]["rad"],-.2 if left else .2)
            self.assertEqual(data["forward"]["along"],int(left))
            self.assertEqual(data["reverse"]["against"],int(not left))
            self.assertEqual(data["rest"]["maxStep"],0)
            self.assertEqual(data["forward"]["bounded"],{"aligned" if left else "opposed":1})
        unbounded = analyze(lines)["vehicles"]["one"]
        self.assertNotIn("bounded",unbounded["corners"]["lf"]["forward"])

    def test_no_interpolation_through_pauses_spawns_or_missing_fields(self):
        lines = [sample(0,None,0.),sample(50,.04,.12),sample(500,.04,2.),
                 sample(550,None,0.),sample(600,60.,3.),sample(600,.04,.1),
                 sample(650,.04,.2,vehicle="two"),sample(700,.04,3.),
                 "[wheel-motion] {",sample(750,.04,1.),
                 '[wheel-motion] {"vehicle":"one","ms":800,"previous":[0,-0.04,0],"drawn":{}}']
        result = analyze(lines,max_omega=70.)
        json.dumps(result,allow_nan=False)
        self.assertIsNone(result["vehicles"]["two"]["steeringSwingDeg"])
        corner = result["vehicles"]["one"]["corners"]["lf"]
        self.assertEqual(corner["usable"],1)
        self.assertEqual(corner["forward"]["bounded"],{"aliasPossible":1})
        self.assertNotIn("reverse",corner)

    def test_isolated_duplicate_position_is_not_rest(self):
        rows = [sample(0,None,0.),sample(50,.09,.3),sample(100,0.,.6),sample(150,.18,.9)]
        self.assertNotIn("rest",analyze(rows)["vehicles"]["one"]["corners"]["lf"])

    def test_acceleration_windows_and_rest_spin(self):
        distances = [.02]*8+[.07]*8+[.02]*8+[0.]*5
        angles = np.cumsum([0]+[3*d for d in distances])
        angles[-1] += .2
        lines = [sample(i*50,d,a) for i,(d,a) in
                 enumerate(zip([None]+distances,angles,strict=True))]
        left = analyze(lines,max_omega=6.)["vehicles"]["one"]["corners"]["lf"]
        self.assertGreater(left["faster"]["along"],0)
        self.assertGreater(left["slower"]["along"],0)
        self.assertEqual(left["rest"]["bounded"],{"spinAtRest":1})


if __name__=="__main__":
    unittest.main()
