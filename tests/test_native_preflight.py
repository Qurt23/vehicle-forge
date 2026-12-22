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
