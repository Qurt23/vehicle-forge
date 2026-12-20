import struct
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from joint_pose import translate, rotation_quaternion
from seat_group import steering_position, steering_target, steering_orientation
from occupant_pose import lines


class OccupantTargets(unittest.TestCase):
    def test_generic_rotated_parent_leaf_targets(self):
        data=bytearray(4096)
        ptrs={124:200,240:400,248:1100,256:1700,160:2400,2432:2600}
        struct.pack_into("<Q",data,160,2400)
        struct.pack_into("<H",data,308,4)
        basis=np.eye(4);basis[:2,:2]=[[0,1],[-1,0]]
        names=("root","seat_dside_f","seat_base_lf","steeringwheel")
        bones=[dict(index=i,parent=0 if i else None,name=name,translation=[0]*3,pivot=[0]*3,bind_matrix=basis)
               for i,name in enumerate(names)]
        targets={"seat_dside_f":np.array([0,.1,0]),"seat_base_lf":np.array([0,.1,0]),"steeringwheel":np.array([0,.2,0])}
        translate(SimpleNamespace(v=data,draw=100,ptr=ptrs.get),bones,targets)
        for i,name in enumerate(names[1:],1):
            value=targets[name][1]
            for at in (400+80*i+16,1700+64*i+48):
                np.testing.assert_allclose(struct.unpack_from("<3f",data,at),[value,0,0])
            np.testing.assert_allclose(struct.unpack_from("<3f",data,2600+48*i+16),[0,value,0])
            np.testing.assert_allclose(struct.unpack_from("<3f",data,1100+64*i+48),[-value,0,0])

    def test_rotation_quaternion_roundtrip(self):
        from vehicle_scene import affine
        for theta in (0.,.3,1.8,np.pi):
            c,s=np.cos(theta),np.sin(theta)
            row=np.array([[1,0,0],[0,c,s],[0,-s,c]])
            got=np.asarray(affine({"rotation":rotation_quaternion(row)}))[:3,:3].T
            np.testing.assert_allclose(got,row,atol=1e-10)

    def test_steering_manual_target_uses_common_source_fit(self):
        cfg={"steering_target":[-.2,.4,-.6]}
        matrix=np.diag([2.,3.,4.,1.]);matrix[:3,3]=[.1,.2,.3]
        with patch("complex_drawable.scene_instances",return_value=matrix):
            np.testing.assert_allclose(steering_position({},b"",cfg,{}),[-.3,2.1,1.4])
        self.assertEqual(steering_target({},b"",cfg),cfg["steering_target"])

    def test_source_geometry_determines_wheel_plane(self):
        angle=.4
        normal=np.array([0,np.cos(angle),np.sin(angle)])
        lateral=np.array([1.,0,0]);vertical=np.cross(lateral,normal)
        world=np.array([.18*(np.cos(t)*lateral+np.sin(t)*vertical) for t in np.linspace(0,2*np.pi,50,endpoint=False)])
        source=world[:,[0,2,1]]*[1,1,-1]
        ref={"drawable":{"skeleton":[{"name":"steeringwheel","bind_matrix":np.eye(4).ravel()}]}}
        with patch("seat_group.steering_component",return_value=source), patch("complex_drawable.scene_instances",return_value=np.eye(4)):
            frame=np.asarray(steering_orientation({},b"",{},ref))
        np.testing.assert_allclose(frame[1],normal,atol=1e-8)
        np.testing.assert_allclose(frame@frame.T,np.eye(3),atol=1e-8)

    def test_one_pose_moves_without_duplicate_or_capture_mutation(self):
        capture={"fit":{"seats":{"left":{"position":[0,0,0]}}},"pose":{"occupants":{"driver":{"joints":{
            "SKEL_Pelvis":[0,.1,0],"SKEL_Spine0":[0,.3,0]}},"passenger":None},"vehicleJoints":{}}}
        first,predicted=lines(capture,np.zeros(3),np.eye(3),{"seat_preview":{"left":{"position":[0,0,0]}}})
        second,changed=lines(capture,np.zeros(3),np.eye(3),{"seat_preview":{"left":{"position":[.2,0,0]}}})
        self.assertFalse(predicted);self.assertTrue(changed)
        self.assertEqual(len(first),len(second))
        np.testing.assert_allclose(second[0][1]-first[0][1],[.2,0,0])
        self.assertEqual(capture["pose"]["occupants"]["driver"]["joints"]["SKEL_Pelvis"],[0,.1,0])


if __name__ == "__main__":
    unittest.main()
