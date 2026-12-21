import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from metadata_control import hash32
from offline_passenger import LAYOUTS, load, lines, clip_name, sample_reference


class OfflinePassengerTests(unittest.TestCase):
    def test_layout_and_source_scale(self):
        p={"template":"different", "fit":{}}
        record=dict(build="1.0.2.1",clip=clip_name("classic"),joints={"SKEL_Pelvis":[0,.1,0],"SKEL_Head":[0,.6,0]})
        with patch("offline_passenger.layout_for",return_value=hash32("layout_car_classic_two_seater")), \
             patch("offline_passenger.cache_path",return_value=Path("fixture")), \
             patch("project.load",return_value=record), patch("offline_passenger.placement",return_value=np.diag([2.,3.,4.,1.])):
            style,points=load(p,{})
        self.assertEqual(style,"classic")
        np.testing.assert_allclose(points["SKEL_Head"],[0,.2,0])
        first=lines((style,points),dict(position=[1.,2.,3.]),np.zeros(3),np.eye(3))
        second=lines((style,points),dict(position=[2.,2.,3.]),np.zeros(3),np.eye(3))
        self.assertEqual(len(first),len(second))
        np.testing.assert_allclose(second[0][1]-first[0][1],[1,0,0])
        rotated=lines((style,points),dict(position=[1.,2.,3.],yaw=30),np.zeros(3),np.eye(3))
        np.testing.assert_allclose(rotated[0][1:],first[0][1:])
        with patch("offline_passenger.layout_for",return_value=0):
            self.assertIsNone(load(p,{}))

    def test_metadata_scale_preserves_root_and_scales_bone_lengths(self):
        import json
        from tempfile import TemporaryDirectory
        from offline_passenger import model_body_scale, scaled_joints
        with TemporaryDirectory() as directory:
            index=Path(directory)/"ped_models.json"
            index.write_text(json.dumps({"version":5,"by_model":{str(hash32("person")):{"outfits":[[123,9,1.08],[456,9,.9]]}}}))
            variation,scale=model_body_scale(index,"person")
        self.assertEqual(variation,123)
        joints=scaled_joints({"SKEL_ROOT":[1,2,3],"SKEL_L_Hand":[1,2.4,3],"IK_L_Hand":[1,2.4,3]},scale)
        np.testing.assert_allclose(joints["SKEL_ROOT"],[1,2,3])
        np.testing.assert_allclose(joints["SKEL_L_Hand"],[1,2.432,3])
        np.testing.assert_allclose(joints["IK_L_Hand"],[1,2.4,3])

    def test_animation_channel_interpolation(self):
        from offline_passenger import sample_channel
        np.testing.assert_allclose(sample_channel([0,1],[[0,0,0],[1,2,3]],.25,"LINEAR"),[.25,.5,.75])
        np.testing.assert_allclose(sample_channel([0,1],[[0,0,0],[1,2,3]],.25,"STEP"),[0,0,0])
        q=sample_channel([0,1],[[0,0,0,1],[0,0,-1,0]],.5,"LINEAR",rotation=True)
        np.testing.assert_allclose(q,[0,0,-2**-.5,2**-.5])
        q=sample_channel([0,1],[[0,0,0,1],[0,0,0,-1]],.5,"LINEAR",rotation=True)
        np.testing.assert_allclose(q,[0,0,0,1])
        with self.assertRaises(ValueError):sample_channel([0,0],[[0],[1]],0,"LINEAR")

    def test_runtime_torso_alignment_does_not_fit_hands(self):
        from compare_occupant_animation import score_pose, LIMBS
        reference={"SKEL_Pelvis":np.array([0.,0.,0.]),"SKEL_Spine0":np.array([0.,0.,1.]),
                   "SKEL_L_Clavicle":np.array([1.,0.,1.])}
        reference.update({name:np.array([i,1.,.5]) for i,name in enumerate(LIMBS)})
        rotation=np.array([[0.,1.,0.],[-1.,0.,0.],[0.,0.,1.]])
        actual={name:point@rotation+np.array([2.,3.,4.]) for name,point in reference.items()}
        actual["SKEL_L_Hand"]+=np.array([.15,0.,0.])
        torso,error=score_pose(reference,actual)
        self.assertAlmostEqual(torso,0.)
        np.testing.assert_allclose(error,[.15,0,0,0],atol=1e-10)

    def test_driver_animation_reference_is_independent_of_passenger(self):
        from offline_passenger import load_driver, cache_path
        p={"template":"different", "fit":{}}
        record=dict(build="1.0.2.1",clip=clip_name("sports","driver"),joints={"SKEL_L_Hand":[1,.6,0],"IK_L_Hand":[1,.6,0]})
        with patch("offline_passenger.layout_for",return_value=hash32("layout_car_sports")), \
             patch("offline_passenger.cache_path",return_value=Path("fixture")) as path, \
             patch("project.load",return_value=record), patch("offline_passenger.placement",return_value=np.diag([2.,3.,4.,1.])):
            style,points=load_driver(p,{})
            self.assertEqual(style,"sports")
            path.assert_called_once_with("sports","driver")
            np.testing.assert_allclose(points["SKEL_L_Hand"],[.5,.2,0])
            self.assertIsNone(load(p,{}))

    def test_real_animation_sampler_hierarchy(self):
        names=["SKEL_ROOT","SKEL_Pelvis","SKEL_Head","SKEL_L_Hand","SKEL_R_Hand","SKEL_L_Foot","SKEL_R_Foot",
               "SKEL_Spine0","SKEL_Spine1","SKEL_Spine2","SKEL_Spine3","SKEL_L_Thigh"]
        nodes=[dict(name=name,translation=[0,.1,0]) for name in names]
        nodes[0]["children"]=list(range(1,len(nodes)))
        channels=[dict(sampler=i,target=dict(node=i,path="rotation")) for i in range(len(nodes))]
        anim=dict(name=clip_name("classic"),channels=channels,samplers=[dict(input=0,output=1) for _ in nodes])
        doc=dict(nodes=nodes,animations=[anim],scenes=[dict(nodes=[0])])
        def accessor(_doc,_blob,index,shape,types):return [(0.,)] if index==0 else [(0.,0.,0.,1.)]
        with patch("glb_geometry.read_glb",return_value=(doc,b"")),patch("glb_geometry.rows",side_effect=accessor):
            points=sample_reference(Path("fixture.glb"),"classic")
        np.testing.assert_allclose(points["SKEL_Head"],[0,.2,0])
        self.assertEqual(LAYOUTS[hash32("layout_car_sports")],"sports")
