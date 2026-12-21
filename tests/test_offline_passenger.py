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

    def test_fixed_grip_sequence_is_projected_without_runtime(self):
        from offline_passenger import fixed_grip_clip, load_steering_sequence
        record=dict(build="1.0.2.1",clip=fixed_grip_clip("classic"),frames=[
            dict(time=0.,joints={"SKEL_L_Hand":[1.,0.,0.]}),
            dict(time=.8,joints={"SKEL_L_Hand":[0.,2.,0.]})])
        with patch("offline_passenger.layout_for",return_value=hash32("layout_car_classic")), \
             patch("offline_passenger.steering_sequence_path",return_value=Path("fixture")), \
             patch("project.load",return_value=record), patch("offline_passenger.placement",return_value=np.diag([2.,4.,1.,1.])):
            sequence=load_steering_sequence({}, {})
            np.testing.assert_allclose(sequence[0][1][1]["SKEL_L_Hand"],[.5,0,0])
            np.testing.assert_allclose(sequence[1][1][1]["SKEL_L_Hand"],[0,.5,0])
            record["frames"][1]["time"]=0.
            with self.assertRaises(ValueError):load_steering_sequence({}, {})

    def test_native_steering_phase_and_drawn_rotation(self):
        from compare_occupant_animation import native_steering_phase, steering_observations
        self.assertAlmostEqual(native_steering_phase(np.pi/4,90),.75)
        self.assertEqual(native_steering_phase(-np.pi,90),0.)
        self.assertEqual(native_steering_phase(np.pi,90),1.)
        observations=[dict(sample=0,speed=0,steeringAngle=0,vehicleRotations={"steeringDrawn":[0,0,0]}),
                      dict(sample=1,speed=2,steeringAngle=.5,vehicleRotations={"steeringDrawn":[0,-np.pi/4,0]})]
        result=steering_observations(observations)
        self.assertAlmostEqual(result[1]["spinDegrees"],-45.)
        self.assertAlmostEqual(result[1]["axisErrorDegrees"],0.)

    def test_runtime_state_evaluates_clip_phase_with_supplied_range(self):
        from offline_passenger import sample_steering_state, fixed_grip_clip
        joints={"SKEL_ROOT":[0,0,0],"SKEL_L_Hand":[1,0,0]}
        with patch("offline_passenger.clip_duration",return_value=.8), \
             patch("offline_passenger.sample_reference",return_value=joints) as sampler:
            phase,result=sample_steering_state(Path("clip.glb"),"sports",np.pi/4,90,1.08)
        self.assertAlmostEqual(phase,.75)
        self.assertAlmostEqual(sampler.call_args.kwargs["time"],.6)
        self.assertEqual(sampler.call_args.kwargs["animation"],fixed_grip_clip("sports"))
        np.testing.assert_allclose(result["SKEL_L_Hand"],[1.08,0,0])

    def test_raw_movenet_dependencies_check_graph_identity(self):
        import struct
        from inspect_movenet_dependencies import node_payloads, inspect_network
        node=bytearray(76)
        struct.pack_into("<HHI",node,0,22,0,0x1234)
        struct.pack_into("<II",node,40,8,1)
        struct.pack_into("<7I",node,48,28,0x01000000,0,0xabcdef,0,0,0)
        header=bytearray(58)
        header[:4]=b"MoVE"
        struct.pack_into("<I",header,4,19)
        struct.pack_into("<I",header,24,12+len(node))
        payload,=node_payloads(bytes(header+node))
        graph=dict(root_hash="00001234",nodes=[dict(offset=0,type_name="MotionTree",type_id=22,index=0,hash="00001234",signal_block_count=1)])
        output=inspect_network(payload,graph)
        self.assertEqual(output["nodes"][0]["signals"][0]["alignedRecords"][0][0],"00abcdef")
        graph["nodes"][0]["hash"]="00000000"
        with self.assertRaises(ValueError):inspect_network(payload,graph)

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
