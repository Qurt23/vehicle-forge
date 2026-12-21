import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from fit_scene import guides, guide_frame
from main import Studio
from viewport import OCCUPANT_COLOR


class OccupantGuides(unittest.TestCase):
    def test_scale_and_oriented_frame(self):
        for factor in (1.,.01,1000.,.00003):
            report=dict(bounds=np.array([[-1,0,-2.3],[1,1.5,2.3]])*factor,wheels={})
            pos=np.array([-.4,.5,.1])*factor
            cfg=dict(orientation=[0,1,0,0],seat_preview=dict(left=dict(position=pos,yaw=30)))
            frame=guide_frame(cfg,report,report["bounds"])
            lines=guides(None,None,cfg,report,frame=frame)
            skeleton=np.array([(a,b) for c,a,b in lines if c==OCCUPANT_COLOR])
            self.assertEqual(len(skeleton),12)
            np.testing.assert_allclose(skeleton[0,0],np.array([.4,.57-.75,-.1])*3.1/4.6)
            if factor==1.:
                reference=skeleton
            else:
                np.testing.assert_allclose(skeleton,reference,atol=1e-8)

    def test_detect_and_edit_steering_target(self):
        app=QApplication.instance() or QApplication([])
        with patch("main.runners.detect"):
            host=Studio()
        host.setAttribute(Qt.WA_DontShowOnScreen)
        host.open(Path(__file__).resolve().parents[1]/"examples/kiri86/kiri86.vehicle")
        host.navigate(4)
        host.detect_steering_target()
        self.assertIn("steering_target",host.p["config"])
        old=np.asarray(host.p["config"]["steering_target"])
        host.guides.setChecked(True)
        host.view.pick("steering")
        host.view.nudge(0,1)
        host.sync()
        self.assertFalse(np.allclose(host.p["config"]["steering_target"],old))
        host.hide()
        host.deleteLater()
        app.processEvents()

    def test_native_pose_is_default_and_reloaded_on_navigation(self):
        app=QApplication.instance() or QApplication([])
        with patch("main.runners.detect"):
            host=Studio()
        host.setAttribute(Qt.WA_DontShowOnScreen)
        host.open(Path(__file__).resolve().parents[1]/"examples/kiri86/kiri86.vehicle")
        cfg=host.p["config"]
        capture=dict(fit=dict(donor=host.p["template"],orientation=cfg["orientation"],
                              placement=np.eye(4).tolist(),seats=deepcopy(cfg["seat_preview"])),
                     pose=dict(sample=17,speed=5.,vehicleJoints={},occupants={"driver":dict(
                         joints={"SKEL_Pelvis":[0,0,0],"SKEL_Head":[0,1,0]})}))
        with patch("occupant_pose.current",side_effect=ValueError("offline")), \
             patch("occupant_pose.cached",return_value=capture), \
             patch("occupant_pose.placement",return_value=np.eye(4)), \
             patch("offline_passenger.load",return_value=None), \
             patch("offline_passenger.load_driver",return_value=None):
            host.navigate(4)
            self.assertEqual(host.pose_state.currentData(),"moving")
            self.assertIs(host.native_occupant_pose,capture)
            self.assertIn("#17",host.seat_status.text())
            self.assertEqual(sum(c==OCCUPANT_COLOR for c,_,_ in host.view.lines),13)
            self.assertIn("Estimated: Passenger",host.seat_status.text())
            v=host.view
            def segments():return np.array([(a,b) for c,a,b in v.lines if c==OCCUPANT_COLOR])
            before=segments()
            v.pick("right"); v.nudge(0,1)
            after=segments()
            self.assertEqual(len(before),len(after))
            self.assertFalse(np.allclose(before[0],after[0]))
            np.testing.assert_allclose(before[-1],after[-1])
            v.pick("left");v.nudge(0,1)
            self.assertEqual(len(segments()),len(before))
        with patch("occupant_pose.current",side_effect=ValueError("offline")), \
             patch("occupant_pose.cached",side_effect=ValueError("no capture")), \
             patch("offline_passenger.load",return_value=None), \
             patch("offline_passenger.load_driver",return_value=None):
            host.pose_state.setCurrentIndex(host.pose_state.findData("stationary"))
            self.assertIsNone(host.native_occupant_pose)
            self.assertFalse(any(c==OCCUPANT_COLOR for c,_,_ in host.view.lines))
        host.hide()
        host.deleteLater()
        app.processEvents()

    def test_native_passenger_reference_without_game(self):
        app=QApplication.instance() or QApplication([])
        with patch("main.runners.detect"):
            host=Studio()
        host.setAttribute(Qt.WA_DontShowOnScreen)
        host.open(Path(__file__).resolve().parents[1]/"examples/kiri86/kiri86.vehicle")
        reference=("classic",{"SKEL_Pelvis":np.array([0.,.1,0.]),"SKEL_Head":np.array([0.,.6,0.])})
        with patch("occupant_pose.current",side_effect=ValueError("offline")), \
             patch("occupant_pose.cached",side_effect=ValueError("no capture")), \
             patch("offline_passenger.load",return_value=reference), \
             patch("offline_passenger.load_driver",return_value=reference):
            host.navigate(4)
            v=host.view
            def segments():return np.array([(a,b) for c,a,b in v.lines if c==OCCUPANT_COLOR])
            before=segments()
            self.assertEqual(len(before),2)
            self.assertIn("native classic reference animation",host.seat_status.text())
            v.pick("right");v.nudge(0,1)
            self.assertEqual(len(segments()),2)
            self.assertFalse(np.allclose(segments(),before))
            v.history(False)
            np.testing.assert_allclose(segments(),before)
        host.hide()
        host.deleteLater()
        app.processEvents()

    def test_offline_steering_phase_uses_native_frames_without_runtime(self):
        app=QApplication.instance() or QApplication([])
        with patch("main.runners.detect"):
            host=Studio()
        host.setAttribute(Qt.WA_DontShowOnScreen)
        host.open(Path(__file__).resolve().parents[1]/"examples/kiri86/kiri86.vehicle")
        frames=[(0.,("classic",{"SKEL_Pelvis":np.array([0.,.1,0.]),"SKEL_Head":np.array([0.,.6,0.])})),
                (.8,("classic",{"SKEL_Pelvis":np.array([0.,.1,0.]),"SKEL_Head":np.array([.1,.6,0.])}))]
        with patch("occupant_pose.current",side_effect=ValueError("offline")) as live, \
             patch("occupant_pose.cached",side_effect=ValueError("offline")), \
             patch("offline_passenger.load",return_value=None), \
             patch("offline_passenger.load_driver",return_value=None), \
             patch("offline_passenger.load_steering_sequence",return_value=frames):
            host.navigate(4)
            live.reset_mock()
            host.pose_state.setCurrentIndex(host.pose_state.findData("offline_fixed_grip"))
            self.assertTrue(host.steering_phase.isEnabled())
            def segments():return np.array([(a,b) for c,a,b in host.view.lines if c==OCCUPANT_COLOR])
            first=segments();host.steering_phase.setValue(1)
            self.assertEqual(len(first),1)
            self.assertEqual(len(segments()),1)
            self.assertFalse(np.allclose(first,segments()))
            self.assertIn("runtime blend",host.seat_status.text())
            self.assertIn("0.800",host.steering_phase_label.text())
            live.assert_not_called()
        host.hide()
        host.deleteLater()
        app.processEvents()

    def test_toggle_live_edits_and_missing_side(self):
        app=QApplication.instance() or QApplication([])
        with patch("main.runners.detect"):
            host=Studio()
        host.setAttribute(Qt.WA_DontShowOnScreen)
        host.open(Path(__file__).resolve().parents[1]/"examples/kiri86/kiri86.vehicle")
        cfg=host.p["config"]
        cfg["seat_preview"]={side:dict(position=[x,.45,0],yaw=0)
                             for side,x in (("left",-.4),("right",.4))}
        host.load_seats()
        host.navigate(4)
        host.pose_state.setCurrentIndex(host.pose_state.findData("estimated"))
        v=host.view
        def segments():
            return np.array([(a,b) for c,a,b in v.lines if c==OCCUPANT_COLOR])
        original=deepcopy(cfg["seat_preview"])
        before=segments()
        self.assertEqual(len(before),24)
        host.show_occupants.setChecked(False)
        self.assertEqual(len(segments()),0)
        self.assertIn("left",v.targets)
        host.show_occupants.setChecked(True)
        self.assertEqual(original,cfg["seat_preview"])
        v.pick("left")
        v.nudge(0,1)
        moved=segments()
        self.assertFalse(np.allclose(before[0],moved[0]))
        v.nudge(3,1)
        self.assertFalse(np.allclose(moved[2],segments()[2]))
        np.testing.assert_allclose(segments()[12:],before[12:])
        host.seat_fields["right"].clear()
        host.preview()
        self.assertEqual(len(segments()),12)
        self.assertIn("Passenger",host.seat_status.text())
        host.hide()
        host.deleteLater()
        app.processEvents()
