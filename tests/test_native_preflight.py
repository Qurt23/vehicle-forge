import unittest
from unittest.mock import patch
import tempfile
import numpy as np
import project
import native_preflight as native


class NativePreflight(unittest.TestCase):
    def setUp(self):
        self.parents=[65535,0,1]
        self.local=np.tile(np.eye(4)[:,:3],(3,1,1))
        self.local[1,3,1]=.6
        self.local[2,3,1]=.2
        self.inv=np.tile(np.eye(4)[:,:3],(3,1,1))
        self.inv[1:,3,1]=[-.6,-.8]

    def mechanical_fixture(self):
        names = []
        poses = []
        def add(name, parent, x=0, y=0, scale=1):
            names.append((name,parent,0))
            pose = np.eye(4)
            pose[:3,:3] *= scale
            pose[3,:2] = x,y
            poses.append(pose)
            return len(names)-1
        root = add("chassis",65535)
        for key in ("steeringwheel","seat_dside_f","seat_pside_f"):
            add(key,root)
        for side, x in (("l",-1),("r",1)):
            for end, y in (("f",2),("r",-2)):
                c = side + end
                steer = add("wheel_turn_"+c, root) if end=="f" else root
                carrier = add("support_"+c, steer, x,y)
                hub = add("hub_"+c, carrier, x,y)
                add("brakedisc_"+c, hub, x,y,.4)
                add("caliper_"+c, carrier, x,y,.4)
                add("wheel_"+c, carrier, 1.1*x,y)
                if side == "r":
                    poses[-1][[0,2],:] *= -1
        return names,np.array(poses),{row[0]:i for i,row in enumerate(names)}

    def test_spindle_and_steering_links(self):
        layout, world, ids = self.mechanical_fixture()
        native.check_axle_links(layout,world)
        for key, parent, expected in (("caliper_rr","hub_rr","caliper"),
                                      ("brakedisc_lf","support_lf","rotating hub"),
                                      ("support_rf","wheel_turn_lf","steering chain")):
            with self.subTest(key=key):
                altered = list(layout)
                altered[ids[key]] = key,ids[parent],0
                with self.assertRaisesRegex(ValueError,expected):
                    native.check_axle_links(altered,world)
        with self.assertRaisesRegex(ValueError,"Ambiguous"):
            native.check_axle_links(layout+[layout[-1]],world)

    def test_visual_joint_must_share_steering_axis_and_suspension(self):
        from wheel_assembly import rolling_joints
        layout, world, ids = self.mechanical_fixture()
        layout.append(("spacer_wheel_rf",ids["support_rf"],0))
        world = np.concatenate((world,world[[ids["hub_rf"]]]))
        joints = rolling_joints(row[0] for row in layout)
        native.check_axle_links(layout,world,joints)
        with self.assertRaisesRegex(ValueError,"rendering joints"):
            native.check_axle_links(layout,world,dict(joints,rf="wheel_rf"))
        with self.assertRaisesRegex(ValueError,"suspension"):
            native.check_axle_links(layout[:-1]+[("spacer_wheel_rf",ids["hub_rf"],0)],world,joints)
        world[-1,3,2] += .02
        with self.assertRaisesRegex(ValueError,"Off-axis"):
            native.check_axle_links(layout,world,joints)

    def test_valid_bind_cannot_mask_an_invalid_axle(self):
        layout, world, ids = self.mechanical_fixture()
        for key, row, xyz, expected in (("wheel_lf",3,(2,2,0),"track"),
                                        ("brakedisc_lr",3,(-1,-2,.2),"Off-axis"),
                                        ("caliper_rf",0,(0,1,0),"direction")):
            changed = world.copy()
            changed[ids[key],row,:3]=xyz
            with self.subTest(key=key), self.assertRaisesRegex(ValueError,expected):
                native.check_axle_links(layout,changed)

    def test_wheel_sections_per_drawable(self):
        names=["chassis","wheel_lf","wheel_rf","wheel_lr","wheel_rr"]
        native.check_wheel_sections(names,"imported")
        native.check_wheel_sections(["chassis","wheel_turn_lf"],"native")
        with self.assertRaisesRegex(ValueError,"wheel_rr"):
            native.check_wheel_sections(names[:-1],"imported")
        with self.assertRaisesRegex(ValueError,"donor wheel"):
            native.check_wheel_sections(names,"native")

    def test_world_pose_and_inverse(self):
        native.verify_pose(self.parents,self.local,self.inv)
        self.inv[2,3,1]=-.2
        with self.assertRaisesRegex(ValueError,"inverse bind"):
            native.verify_pose(self.parents,self.local,self.inv)

    def test_bad_parent(self):
        for parent in (65535,2,3):
            with self.assertRaisesRegex(ValueError,"parent"):
                native.verify_pose([65535,parent,1],self.local,self.inv)

    def test_singular_nan_truncated(self):
        for value in (0,np.nan,np.inf):
            self.local[1,0,0]=value
            with self.assertRaises(ValueError):
                native.verify_pose(self.parents,self.local,self.inv)
        with self.assertRaisesRegex(ValueError,"Incomplete"):
            native.verify_pose(self.parents,self.local[:-1],self.inv)

    def test_bad_skeleton_pointer(self):
        blob=bytearray(16+256)
        blob[:8]=b"RSC8\x62\x1f\0\0"
        native.struct.pack_into("<I",blob,8,256)
        native.struct.pack_into("<Q",blob,16+24,0x50000030)
        with self.assertRaisesRegex(ValueError,"resource link"):
            native.inspect_fragment(blob)

    def test_lod_mismatch(self):
        with tempfile.TemporaryDirectory() as work:
            for tag in ("","_mid","_hi"):
                (project.Path(work)/("fixture"+tag+".zft")).touch()
            good=(self.parents,[self.local,self.inv])
            with patch.object(native,"inspect_fragment",side_effect=[good,good,([65535],good[1])]):
                with self.assertRaisesRegex(ValueError,"fixture_hi.zft"):
                    native.check_package(project.Path(work),"fixture")
