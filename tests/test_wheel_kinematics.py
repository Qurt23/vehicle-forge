"""Motion must be inferred from signed, sufficiently sampled observations."""
import os
from pathlib import Path
import struct
import unittest

import numpy as np

from wheel_assembly import CORNERS, FAMILIES, WheelPlan
from wheel_kinematics import _frame, _probe, native_motion, screen_motion, verify_kinematics


def rotation(axis, angle):
    """Right handed rotation of column vectors."""
    a, b = (axis+1)%3, (axis+2)%3
    r = np.eye(3)
    r[a,a] = r[b,b] = np.cos(angle)
    r[b,a] = np.sin(angle)
    r[a,b] = -r[b,a]
    return r


class WheelFrames(unittest.TestCase):
    def setUp(self):
        self.centres = {c:np.array([-1 if c[0]=="l" else 1, 2 if c[1]=="f" else -2, .4])
                        for c in CORNERS}
        self.frame = _frame(self.centres)

    def test_signed_native_steps_drive_both_sides_in_the_same_direction(self):
        from wheel_kinematics import _drive_signs, _rolling_basis
        # A non-axis-aligned vehicle and a right socket already facing inward.
        # These are attachment transforms, independent of vertex mirroring.
        yaw = rotation(2, .47)
        centres = {key: yaw @ value + [4, -5, .2] for key, value in self.centres.items()}
        frame, signs = _drive_signs(centres)
        for corner in CORNERS:
            raw = yaw.T
            if corner == "rr":
                raw = rotation(1, np.pi) @ raw
            target = _rolling_basis(raw, frame, signs[corner])
            self.assertAlmostEqual(np.linalg.det(target), 1.)
            np.testing.assert_array_equal(_rolling_basis(target, frame, signs[corner]), target)
            if corner != "rf":
                np.testing.assert_array_equal(raw, target)
            # Replay signed *local* steps measured on opposite native spindles.
            # Compare a model-space tread point after the new inverse bind.
            for direction in (1, -1):
                step = direction * (.03 if corner.startswith("r") else -.03)
                motion = target.T @ rotation(0, step).T @ target
                _, forward, up = frame
                self.assertGreater((up @ motion) @ forward * direction, 0)
                self.assertLess((-up @ motion) @ forward * direction, 0)
                if corner == "rf":
                    stale = raw.T @ rotation(0, step).T @ raw
                    self.assertLess((up @ stale) @ forward * direction, 0)
        with self.assertRaisesRegex(ValueError, "spindle"):
            _rolling_basis(np.diag([-1, 1, 1]), self.frame, 1)

    def test_rolling_pose_serializes_without_moving_wheels_or_other_joints(self):
        from reference_data import extract
        from reference_fragment import ReferenceFragment
        from wheel_kinematics import align_rolling_joints, verify_rolling_pose
        from native_preflight import verify_pose
        folder = os.getenv("FORGE_TEST_PHOENIX_DIR")
        if not folder:
            self.skipTest("set FORGE_TEST_PHOENIX_DIR for native rolling frame tests")
        for donor in ("phoenix", "deviant"):
            if donor == "deviant" and not (Path(folder)/"deviant.zft").exists():
                continue
            for suffix in ("", "_hi", "_mid"):
                path = Path(folder)/(donor+suffix+".zft")
                f = ReferenceFragment(path)
                ref = extract(path)
                bones = ref["drawable"]["skeleton"]
                layout = [(b["name"], b["parent"] if b["parent"] is not None else 65535, None)
                          for b in bones]
                parents = [b[1] for b in layout]
                sk = f.ptr(f.draw + 24)
                def pose():
                    local, inv = (np.frombuffer(f.v, "<f4", 16*len(bones), f.ptr(sk+field))
                                  .reshape(-1,4,4)[:,:,:3] for field in (56, 48))
                    return verify_pose(parents, local, inv), inv
                old = pose()[0]
                with self.assertRaisesRegex(ValueError, "against native travel"):
                    verify_rolling_pose(f, layout, *pose())
                align_rolling_joints(f, bones)
                once = bytes(f.v)
                align_rolling_joints(f, bones)
                self.assertEqual(bytes(f.v), once)
                verify_rolling_pose(f, layout, *pose())
                result = verify_kinematics(f, ref, None, rolling=True)
                self.assertTrue(all(c["travelAligned"] for c in result["corners"].values()))
                new = pose()[0]
                np.testing.assert_allclose(new[:,3,:], old[:,3,:], atol=1e-6)
                others = [b["index"] for b in bones if b["name"] not in {"wheel_rf", "wheel_rr"}]
                np.testing.assert_allclose(new[others], old[others], atol=1e-6)
                i = result["corners"]["rf"]["wheel"]
                struct.pack_into("<4f", f.v, f.ptr(sk+40) + 80*i, 0, 0, 0, 1)
                with self.assertRaisesRegex(ValueError, "rotation descriptor"):
                    verify_rolling_pose(f, layout, *pose())

    def test_paired_socket_signs_and_authored_rotation_are_distinct(self):
        for c,pivot in self.centres.items():
            scale = np.array([-1,1,-1] if c.startswith("r") else [1,1,1])
            bind = np.diag(np.r_[scale,1.])
            bind[3,:3] = pivot
            inverse = np.linalg.inv(bind)[:,:3]
            result = _probe(bind,inverse,scale,self.frame)
            self.assertEqual((result["localAxis"],result["forwardSign"],result["reverseSign"]),(0,-1,1))
            self.assertAlmostEqual(result["contactForwardProjection"],-1)
            # Same rest matrix but a rotated quaternion frame, not a socket scale.
            authored = _probe(bind,inverse,np.ones(3),self.frame)
            self.assertEqual(authored["forwardSign"], -scale[0])

    def test_rotated_axle_bad_pivot_and_unaccounted_mirror(self):
        bind = np.eye(4)
        bind[:3,:3] = rotation(2,np.pi/2)
        bind[3,:3] = self.centres["lf"]
        inv = np.linalg.inv(bind)[:,:3]
        probe = _probe(bind,inv,np.ones(3),self.frame)
        self.assertEqual((probe["localAxis"],probe["forwardSign"]),(1,-1))
        with self.assertRaisesRegex(ValueError,"pivot"):
            _probe(bind,np.eye(4)[:,:3],np.ones(3),self.frame)
        with self.assertRaisesRegex(ValueError,"rotation frame"):
            _probe(bind,inv,np.array([-1,1,1]),self.frame)

    def test_native_tiers_and_imported_brake_owners(self):
        from reference_data import extract
        from reference_fragment import ReferenceFragment
        from vehicle_fit import orient_right_wheels
        folder = os.getenv("FORGE_TEST_PHOENIX_DIR")
        if not folder:
            self.skipTest("set FORGE_TEST_PHOENIX_DIR to exercise native wheel bind frames")
        bindings, diagnostics = {}, {}
        for i,c in enumerate(sorted(CORNERS)):
            parts = []
            diagnostics[c] = dict(primitives=parts)
            for j,family in enumerate(sorted(FAMILIES)):
                owner = "caliper" if family=="calipers" else "wheel"
                bindings[i,j] = owner
                parts.append(dict(node=i,primitive=j,families=[family],joint=owner+"_"+c))
        plan = WheelPlan(tuple(FAMILIES),bindings,diagnostics=diagnostics)
        for donor in ("phoenix","deviant"):
            if donor=="deviant" and not (Path(folder)/"deviant.zft").exists():
                continue
            for suffix in ("","_mid","_hi"):
                path = Path(folder)/(donor+suffix+".zft")
                ref = extract(path)
                f = ReferenceFragment(path)
                imported = verify_kinematics(f,ref,plan)["corners"]
                rotor = sorted(FAMILIES).index("brakediscs")
                bindings[0,rotor] = "caliper"
                with self.assertRaisesRegex(ValueError,"spin ownership"):
                    verify_kinematics(f,ref,plan)
                bindings[0,rotor] = "wheel"
                f.v = bytearray(orient_right_wheels(f.v))
                native = verify_kinematics(f,ref,None)["corners"]
                for c in CORNERS:
                    self.assertEqual(native[c]["forwardSign"],imported[c]["forwardSign"])
                    self.assertEqual(imported[c]["forwardSign"],-1)
                    self.assertEqual(imported[c]["disc"],imported[c]["wheel"])
                    self.assertNotEqual(native[c]["disc"],native[c]["wheel"])
                with self.assertRaisesRegex(ValueError,"socket scale"):
                    verify_kinematics(f,ref,plan)
                # Change only a runtime quaternion, leaving local and inverse
                # bind matrices consistent with one another.
                i = native["rf"]["wheel"]
                descriptor = f.ptr(f.ptr(f.draw+24)+40) + 80*i
                original = f.v[descriptor:descriptor+16]
                struct.pack_into("<4f",f.v,descriptor,0,1,0,0)
                with self.assertRaisesRegex(ValueError,"animation descriptor"):
                    verify_kinematics(f,ref,None)
                if struct.unpack_from("<Q",f.v,160)[0]:
                    f.v[descriptor:descriptor+16] = original
                    cache = f.ptr(f.ptr(160)+32) + 48*i
                    struct.pack_into("<4f",f.v,cache+32,0,1,0,0)
                    with self.assertRaisesRegex(ValueError,"cached world transform"):
                        verify_kinematics(f,ref,None)


class WheelMotion(unittest.TestCase):
    def test_both_views_crossing_phase_wrap_stopping_and_reversing(self):
        travel = np.array([0,1,1,0,-1])
        angles = np.pi-.01 + .06*travel
        centers = np.column_stack((30*travel,np.arange(5)))
        for facing in (-1,1):
            marks = centers + 40*np.column_stack((facing*np.sin(angles),-np.cos(angles)))
            rows = screen_motion(np.arange(5)/60,centers,marks,travel,
                                 facing=facing,repeats=1,max_omega=4.)
            self.assertEqual([r["result"] for r in rows],["aligned","noResolvedSpin","aligned","aligned"])
            np.testing.assert_allclose([r["apparentRadians"] for r in rows],np.diff(angles))

    def test_repeated_spokes_alias_after_frame_drop(self):
        t = [0,.02,.12]
        phase = np.array(t)*3.8
        marks = np.column_stack((np.sin(phase),-np.cos(phase)))
        def sample(**kwargs):
            return screen_motion(t,np.zeros_like(marks),marks,t,facing=1,repeats=12,**kwargs)
        rows = sample(max_omega=4.)
        self.assertEqual(rows[0]["result"],"aligned")
        self.assertLess(rows[1]["apparentRadians"],0)
        self.assertEqual(rows[1]["result"],"aliasPossible")
        self.assertEqual(sample()[0]["result"],"aliasPossible")
        self.assertEqual(sample(max_omega=1.)[0]["result"],"inconsistentBound")
        self.assertEqual(sample(max_omega=4.,phase_error=.1)[0]["result"],"aliasPossible")

    def test_native_steering_camber_wheelspin_and_fixed_caliper(self):
        times = np.arange(5)*.05
        parents = np.array([rotation(2,t*3) @ rotation(1,t) for t in times])
        spin = [0,-.12,-.16,-.25,-.11]
        wheels = np.array([p @ rotation(0,s) @ rotation(1,np.pi)
                           for p,s in zip(parents,spin,strict=True)])
        def measure(samples,axle=(1,0,0)):
            return native_motion(times,samples,parents,[0,1,1,0,-1],axle,max_omega=3.)
        rows = measure(wheels)
        self.assertEqual([r["result"] for r in rows],["aligned","spinAtRest","opposed","aligned"])
        self.assertTrue(all(r["result"]=="noResolvedSpin" for r in measure(parents)))
        with self.assertRaisesRegex(ValueError,"axle"):
            measure(wheels,(0,1,0))
        with self.assertRaisesRegex(ValueError,"rotation samples"):
            measure(wheels @ np.diag([-1,1,1]))


if __name__ == "__main__":
    unittest.main()
