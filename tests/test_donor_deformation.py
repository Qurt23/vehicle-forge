import struct
import unittest
from unittest.mock import patch

import numpy as np

from donor_deformation import bindings, records, transfer


class DonorDeformation(unittest.TestCase):
    def test_retained_lamp_requires_samples_on_its_own_joint(self):
        names = ["chassis", "door_dside_f", "door_pside_f", "bonnet_mesh",
                 "boot_mesh", "indicator_lf", "indicator_lf_glass", "taillight_l"]
        skeleton = [dict(index=i, name=n) for i,n in enumerate(names)]
        rows = np.arange(7), np.zeros((7,3)), np.arange(7, dtype="<u8")
        with patch("donor_deformation.rigid_samples", return_value=[rows]):
            samples = bindings(None, 0, "phoenix", skeleton)
        self.assertEqual(transfer(samples, 6, [(0,0,0)]), struct.pack("<Q", 6))
        with self.assertRaisesRegex(ValueError, "joint 7"):
            transfer(samples, 7, [(0,0,0)])

    def test_nearest_vertex_stays_on_its_own_part_across_batches(self):
        samples = {
            0: (np.array([[0, 0, 0], [0, 2, 3]]), np.array([1, 2], dtype="<u8")),
            3: (np.array([[0, 2, 2]]), np.array([0xfedcba9876543210], dtype="<u8")),
        }
        points = [(0, 2, 2)] * 64 + [(0, 0, 1)]
        self.assertEqual(transfer(samples, 0, points), struct.pack("<65Q", *([2]*64+[1])))
        self.assertEqual(transfer(samples, 3, points), bytes.fromhex("1032547698badcfe")*65)
        with self.assertRaisesRegex(ValueError, "joint 4"):
            transfer(samples, 4, points)

    def test_only_deviant_can_source_lids_from_parents(self):
        names = ["chassis", "door_dside_f", "door_pside_f", "bonnet", "boot",
                 "bonnet_mesh", "boot_mesh"]
        skeleton = [dict(index=i, name=n) for i, n in enumerate(names)]
        def sample(indices):
            return np.array(indices), np.zeros((len(indices), 3)), np.array(indices, dtype="<u8")
        with patch("donor_deformation.rigid_samples", return_value=[sample([1, 2]), sample([0, 3, 4])]):
            samples = bindings(None, 0, "deviant", skeleton)
            self.assertEqual([samples[k][1].item() for k in (0, 1, 2, 5, 6)], [0, 1, 2, 3, 4])
            with self.assertRaisesRegex(ValueError, "bonnet_mesh"):
                bindings(None, 0, "phoenix", skeleton)
        with patch("donor_deformation.rigid_samples", return_value=[sample(range(7))]):
            samples = bindings(None, 1, "deviant", skeleton)
            self.assertEqual([samples[k][1].item() for k in (5, 6)], [5, 6])
        with patch("donor_deformation.rigid_samples", return_value=[sample([0, 1, 3, 4])]):
            with self.assertRaisesRegex(ValueError, "door_pside_f"):
                bindings(None, 0, "deviant", skeleton)

    def test_steering_binding_uses_same_named_donor_joint_when_base_has_no_samples(self):
        from donor_deformation import steering_binding
        joint=dict(name="steeringwheel",index=12,bind_matrix=np.eye(4).ravel())
        stock=(np.array([12,99]),np.array([[1.,2.,3.],[0,0,0]]),np.array([0x800c,99],dtype="<u8"))
        with patch("donor_deformation.rigid_samples",side_effect=[[],[stock]]), \
             patch("reference_data.reference",return_value=(None,{"drawable":{"skeleton":[joint]}})), \
             patch("reference_fragment.ReferenceFragment"):
            result=steering_binding(None,0,"example",[joint])
            self.assertEqual(transfer(result,12,[(1,2,3)]),struct.pack("<Q",0x800c))
        bad=dict(joint,index=13)
        with patch("donor_deformation.rigid_samples",return_value=[]), \
             patch("reference_data.reference",return_value=(None,{"drawable":{"skeleton":[bad]}})):
            with self.assertRaisesRegex(ValueError,"Incompatible steering joint"):steering_binding(None,0,"example",[joint])

    def test_slot_and_declaration_must_agree_with_allocation(self):
        decl = bytearray(320)
        decl[208+33], decl[260+33] = 8, 16
        struct.pack_into("<I", decl, 33*4, 128)
        data = bytearray(128)
        struct.pack_into("<I", data, 17*4, (64 << 8) | 0x42)
        data.extend(struct.pack("<QQ", 17, 23))
        self.assertEqual(records(decl, data, 0, 0, len(data), 2).tolist(), [17, 23])
        with self.assertRaisesRegex(ValueError, "deformation stream"):
            records(decl, data, 0, 0, len(data)-1, 2)
        struct.pack_into("<I", decl, 33*4, 120)
        with self.assertRaisesRegex(ValueError, "deformation stream"):
            records(decl, data, 0, 0, len(data), 2)
