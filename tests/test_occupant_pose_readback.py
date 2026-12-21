import unittest
import numpy as np
from occupant_pose_readback import source_points, source_pose


class OccupantPoseReadbackTests(unittest.TestCase):
    def test_roundtrip_scaled_rotated_source_and_missing_joint(self):
        matrix = np.array([[0,0,2,.1],[0,3,0,-.2],[-4,0,0,.3],[0,0,0,1.]])
        source = np.array([.3,.5,-.4,1.])
        x,y,z,_ = matrix @ source
        result = source_points({"hand":[x,-z,y],"missing":None},matrix)
        np.testing.assert_allclose(result["hand"],source[:3])
        self.assertIsNone(result["missing"])

    def test_reject_other_model_and_nonfinite_observation(self):
        with self.assertRaises(ValueError):
            source_pose({"vehicle":"1234"},np.eye(4),"abcd")
        with self.assertRaises(ValueError):
            source_points({"hip":[1,np.nan,2]},np.eye(4))


if __name__ == "__main__":
    unittest.main()
