import unittest
import numpy as np
from emitter_layout import JOINTS, layout, compile_layout


class LampLayout(unittest.TestCase):
    def setUp(self):
        self.cfg = {"orientation":[0,0,0,1]}
        self.doc = {"nodes":[],"scenes":[{"nodes":[]}]}
        self.fit = np.diag([.01,.01,.01,1])
        self.bones = [dict(name=name,pivot=[-.7,2,.3]) for name in JOINTS]

    def rows(self,geometry=False):
        lamps = {"0:0:1":{"position":[-60,40,-180]}} if geometry else {}
        return layout(self.doc,self.cfg,lamps,{"0:0:1":[1]},
                      {(0,0):{1:"headlight_l"}},self.bones,self.fit,
                      [[-100,0,-220],[100,130,220]])

    def test_no_surfaces_and_separate_high(self):
        rows = self.rows()
        self.assertEqual(len(rows),14)
        self.cfg.update(light_positions={"joint:headlight_l":[-65,45,-200]},
                        headlamp_aim={"joint:headlight_l":[8,-4]})
        pos,_,aim = compile_layout(rows,self.cfg,self.fit)
        np.testing.assert_allclose(pos["headlight_l"],[-.65,2,.45])
        self.assertEqual(aim["joint:headlight_hi_l"],[8,-4])
        self.cfg["light_positions"]["joint:headlight_hi_l"] = [-52,38,-190]
        pos,_,_ = compile_layout(rows,self.cfg,self.fit)
        np.testing.assert_allclose(pos["headlight_hi_l"],[-.52,1.9,.38])
        self.cfg["inactive_lamp_edits"] = {"joint:headlight_l":True}
        pos,_,aim = compile_layout(rows,self.cfg,self.fit)
        np.testing.assert_allclose(pos["headlight_l"],[-.7,2,.3])
        self.assertFalse(aim)

    def test_joint_over_geometry_and_saved_override(self):
        key = "0:0:1"
        self.assertEqual(self.rows(True)[key][3],"Detected geometry")
        self.doc = {"nodes":[{"children":[1],"scale":[2]*3},
                            {"name":"headlight_l","translation":[-35,20,-90]}],
                    "scenes":[{"nodes":[0]}]}
        self.assertEqual(self.rows(True)[key][1],[-70,40,-180])
        self.cfg["light_positions"] = {key:[-58,44,-180]}
        pos,_,_ = compile_layout(self.rows(True),self.cfg,self.fit)
        np.testing.assert_allclose(pos["headlight_l"],[-.58,1.8,.44])
