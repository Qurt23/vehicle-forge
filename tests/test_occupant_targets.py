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

    def test_manual_steering_plane_normal_uses_inverse_transpose(self):
        ref={"drawable":{"skeleton":[{"name":"steeringwheel","bind_matrix":np.eye(4).ravel()}]}}
        cfg={"steering_normal":[.2,.3,-1.]}
        fit=np.diag([2.,3.,4.,1.])
        with patch("complex_drawable.scene_instances",return_value=fit):
            frame=np.asarray(steering_orientation({},b"",cfg,ref))
            expected=np.array([.2/2,1./4,.3/3]);expected/=np.linalg.norm(expected)
            np.testing.assert_allclose(frame[1],expected)
            np.testing.assert_allclose(frame@frame.T,np.eye(3),atol=1e-8)
            with self.assertRaises(ValueError):steering_orientation({},b"",{"steering_normal":[0,0,0]},ref)

    def test_seat_yaw_rotates_sibling_base_about_the_editable_seat_marker(self):
        from seat_group import translate as seat_translate, yaw_matrix
        marker=dict(name="seat_pside_f",index=1,parent=0,pivot=[.4,0,.1],bind_matrix=np.eye(4))
        base=dict(name="seat_base_rf",index=2,parent=0,pivot=[.4,-.2,0],bind_matrix=np.eye(4))
        with patch("reference_fragment.FragmentView",return_value=SimpleNamespace(v=bytearray(b"test"))), \
             patch("joint_pose.translate") as transfer,patch("joint_pose.rotate_leaf") as rotate:
            seat_translate(b"test",[dict(name="root",index=0,parent=None),marker,base],{"right":[0,.03,0]},False,seat_yaws={"right":15})
            positions=transfer.call_args.args[2]
            np.testing.assert_allclose(positions["seat_pside_f"],[.4,.03,.1])
            np.testing.assert_allclose(positions["seat_base_rf"],np.array([.4,.03,.1])+np.array([0,-.2,-.1])@yaw_matrix(15))
            self.assertEqual(rotate.call_count,2)
            for call in rotate.call_args_list:np.testing.assert_allclose(call.args[3],yaw_matrix(15))
        with self.assertRaises(ValueError):yaw_matrix(31)

    def test_mover_trial_rotates_complete_subtree_about_marker(self):
        from occupant_mover_trial import rotate_subtree
        from seat_group import yaw_matrix
        from native_preflight import verify_pose
        data=bytearray(4096)
        ptrs={124:200,240:400,248:1100,256:1700}
        struct.pack_into("<H",data,308,5)
        parents=[65535,0,1,1,0]
        local=np.tile(np.eye(4),(5,1,1))
        local[1,3,:3]=[.3,-.2,0]
        local[2,3,:3]=[0,.2,.1]
        local[3,3,:3]=[0,-.2,0]
        local[4,3,:3]=[-.4,0,0]
        world=local.copy()
        for i,parent in enumerate(parents[1:],1):world[i]=local[i]@world[parent]
        for i in range(5):
            struct.pack_into("<4f",data,400+80*i,0,0,0,1)
            struct.pack_into("<3f",data,400+80*i+16,*local[i,3,:3])
            for k in range(4):
                struct.pack_into("<3f",data,1700+64*i+16*k,*local[i,k,:3])
                struct.pack_into("<3f",data,1100+64*i+16*k,*np.linalg.inv(world[i])[k,:3])
        bones=[dict(index=i,parent=None if i==0 else parent) for i,parent in enumerate(parents)]
        turn=yaw_matrix(15)
        rotate_subtree(SimpleNamespace(v=data,draw=100,ptr=ptrs.get),bones,1,2,turn)
        got_local,got_inv=[np.frombuffer(data,"<f4",5*16,at).reshape(5,4,4)[:,:,:3] for at in (1700,1100)]
        got=verify_pose(parents,got_local,got_inv)
        np.testing.assert_allclose(got[2,3,:3],world[2,3,:3],atol=1e-6)
        np.testing.assert_allclose(got[3,3,:3],world[2,3,:3]+(world[3,3,:3]-world[2,3,:3])@turn,atol=1e-6)
        np.testing.assert_allclose(got_local[2:4],local[2:4,:,:3],atol=1e-6)
        np.testing.assert_allclose(got[4],world[4],atol=1e-6)

    def test_semantic_steering_geometry_only_binds_unique_non_road_wheel(self):
        from complex_drawable import parts
        from vehicle_scene import IDENTITY
        doc=dict(nodes=[dict(name="steering_wheel",mesh=0),dict(name="dashboard",mesh=1)],
                 meshes=[dict(primitives=[dict(material=0)]),dict(primitives=[dict(material=0)])],materials=[{}])
        ref=dict(drawable=dict(skeleton=[dict(name="chassis",index=0),dict(name="steeringwheel",index=1)]))
        vertices=[(0.,0.,0.),(.01,0.,0.),(0.,.01,0.)]
        streams=(vertices,[(0.,0.,1.)]*3,None,{"TEXCOORD_0":[(0,0),(1,0),(0,1)]},[0,1,2])
        cfg=dict(wheel_source="native",apply_seat_anchors=True)
        with patch("complex_drawable.scene_instances",return_value=[(0,IDENTITY,None),(1,IDENTITY,None)]), \
             patch("complex_drawable.scene_nodes",return_value=([(0,IDENTITY,None),(1,IDENTITY,None)],{})), \
             patch("panels.assignments",return_value={}),patch("complex_drawable.primitive_streams",return_value=streams):
            for enabled in (True,False):
                cfg["apply_seat_anchors"]=enabled
                for grid in (0,.025,.08):
                    with self.subTest(anchors=enabled,grid=grid):
                        out=list(parts(doc,b"",cfg,ref,grid))
                        self.assertEqual(sum(item[-2]==1 for item in out),1)
            # An explicitly empty selection from the fitting pass suppresses
            # even a named mesh if the pivot could not safely be assigned.
            self.assertTrue(all(item[-2]==0 for item in parts(doc,b"",cfg,ref,0,steering=set())))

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
