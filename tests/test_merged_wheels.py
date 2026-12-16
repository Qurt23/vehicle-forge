import unittest
import numpy as np
import project
from fit_scene import combined_tires, wheel_only_nodes


class MergedWheelTests(unittest.TestCase):
    def test_four_hubs_in_one_node(self):
        points = np.array([(x+dx, .32+.32*np.cos(t), z+.32*np.sin(t))
                           for x in (-.8,.8) for z in (-1.35,1.35)
                           for dx in (-.11,.11)
                           for t in np.linspace(0,2*np.pi,33)])
        nodes = [{"name":"Rubber"}, {"name":"Metal"}, {"name":"Body"}]
        pieces = [(0,points,"tire"), (1,points.copy(),"rim"),
                  (2,np.vstack((points,[[0,1,0]])),"paint")]
        wheels = combined_tires(pieces,nodes,{0:np.eye(4)},
                                  np.array([-1,0,-2.3]),np.array([1,1.5,2.3]))
        self.assertEqual(set(wheels),set(project.OPPOSITE))
        np.testing.assert_allclose(wheels["lf"]["point"],[-.8,.32,-1.35])
        self.assertEqual(wheel_only_nodes(pieces,nodes,wheels,{}),["Metal"])
        self.assertFalse(combined_tires([(0,points[:132],"tire")],nodes,{0:np.eye(4)},
                                        np.array([-1,0,-2.3]),np.array([1,1.5,2.3])))
