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
