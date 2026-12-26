import struct
import unittest
from unittest.mock import patch

import numpy as np

from donor_deformation import bindings, records, transfer


class DonorDeformation(unittest.TestCase):
    def test_fixed_shell_and_lamps_never_inherit_the_first_door(self):
        from donor_deformation import fixed_bindings
        bones=[dict(name=name,index=i) for i,name in enumerate(
            ("chassis","door_pside_f","headlight_l","indicator_rf","headlight_l_glass"))]
        for lod in (0,1):
            ids=np.array([1,4,0,3,2])
            values=np.array([77,44,11,33,22],dtype="<u8")+lod*100
            row=ids,np.zeros((5,3)),values
            with patch("donor_deformation.rigid_samples",return_value=[row]):
                result=fixed_bindings(None,lod,"schafter3",bones)
            self.assertEqual(set(result),{0,2,3,4})
            for index,bone in enumerate(ids[1:],1):
                self.assertEqual(transfer(result,bone,[(0,0,0)]),values[index:index+1].tobytes())

    def test_coarse_missing_lamp_requires_matching_high_bind(self):
        from donor_deformation import fixed_bindings
        bones=[dict(name=name,index=i,parent=0,bind_matrix=[1,0,0]) for i,name in enumerate(
            ("chassis","headlight_r"))]
        coarse=np.array([0]),np.zeros((1,3)),np.array([11],dtype="<u8")
        high=np.array([0,1]),np.zeros((2,3)),np.array([22,33],dtype="<u8")
        for changed in (None,dict(index=5),dict(parent=2),dict(bind_matrix=[.99,0,0])):
            source=[bones[0],bones[1] | (changed or {})]
            with self.subTest(changed=changed), \
                    patch("donor_deformation.rigid_samples",side_effect=[[coarse],[high]]), \
                    patch("reference_data.reference",return_value=(None,dict(drawable=dict(skeleton=source)))), \
                    patch("reference_fragment.ReferenceFragment"):
                if changed:
                    with self.assertRaisesRegex(ValueError,"Incompatible headlight_r"):
                        fixed_bindings(None,1,"schafter3",bones)
                else:
                    samples=fixed_bindings(None,1,"schafter3",bones)
                    self.assertEqual(samples[0][1].tolist(),[11])
                    self.assertEqual(samples[1][1].tolist(),[33])

    def test_selected_panels_exclude_other_owners_and_refresh_each_lod(self):
        names = ["chassis", "door_dside_f", "window_lf", "indicator_lf", "door_pside_f"]
        skeleton = [dict(index=i, name=name) for i, name in enumerate(names)]
        # The template vertex belongs to the opposite door. All points coincide.
        for lod in (0, 1):
            words = np.arange(5, dtype="<u8") + 100 * lod
            rows = np.array([4, 1, 2, 3, 0]), np.zeros((5, 3)), words
            with patch("donor_deformation.rigid_samples", return_value=[rows]) as read:
                samples = bindings(None, lod, "phoenix", skeleton, panel_roles=["door_left"])
                read.assert_called_once_with(None, lod)
            self.assertEqual(set(samples), {0, 1})
            for joint, index in ((0, 4), (1, 1)):
                self.assertEqual(transfer(samples, joint, [(0, 0, 0)]), words[index:index+1].tobytes())

    def test_selected_panel_requires_its_own_samples(self):
        skeleton = [dict(index=0, name="chassis"), dict(index=1, name="door_dside_f")]
        rows = np.array([0]), np.zeros((1, 3)), np.array([123], dtype="<u8")
        with patch("donor_deformation.rigid_samples", return_value=[rows]):
            with self.assertRaisesRegex(ValueError, "door_dside_f at LOD 1"):
                bindings(None, 1, "phoenix", skeleton, panel_roles=["door_left"])

    def test_local_panel_writer_without_retained_windows(self):
        import os
        from pathlib import Path
        from complex_drawable import DrawableWriter
        from donor_deformation import rigid_samples
        from native_preflight import inspect_fragment
        from panels import JOINTS
        from reference_data import extract
        from reference_fragment import ReferenceFragment
        from resource_packer import ResourcePacker
        from vehicle_glass import is_glass

        directory = os.getenv("FORGE_TEST_PHOENIX_DIR")
        if not directory:
            self.skipTest("set FORGE_TEST_PHOENIX_DIR to an authorized Phoenix reference directory")
        for suffix in ("_hi", "_mid", ""):
            path = Path(directory) / ("phoenix" + suffix + ".zft")
            fragment = ReferenceFragment(path)
            reference = extract(path)
            bones = reference["drawable"]["skeleton"]
            by_name = {bone["name"]: bone for bone in bones}
            writer = DrawableWriter(fragment, 0)
            slot = next(i for i in range(100) if not is_glass(fragment.v, fragment.group, i))
            items = []
            for role, name in [("body", "chassis"), *JOINTS.items()]:
                bone = by_name[name]
                x, y, z = bone["pivot"]
                length = .5 if role == "hood" else -.5
                points = [(x,y,z), (x+.1,y,z), (x,y+length,z+.15)]
                uv = {"TEXCOORD_0": [(0,0), (1,0), (0,1)]}
                items.append((points, [(0,0,1)]*3, uv, [0,1,2], bone["index"], slot))

            levels = [lod for lod in range(4) if struct.unpack_from("<Q", fragment.v, fragment.draw+80+8*lod)[0]]
            sources = {lod: bindings(fragment, lod, "phoenix", bones) for lod in levels}
            with patch("complex_drawable.parts", return_value=items):
                writer.replace({}, b"", {"panels": dict(JOINTS)}, reference, 0)
            for lod, samples in sources.items():
                sections = rigid_samples(fragment, lod)
                for (ids, _, words), item in zip(sections, items, strict=True):
                    with self.subTest(tier=suffix, lod=lod, joint=item[4]):
                        self.assertTrue((ids == item[4]).all())
                        self.assertEqual(words.tobytes(), transfer(samples, item[4], item[0]))
            raw = ResourcePacker.stored_vehicle_fragment(fragment.v, fragment.p)
            inspect_fragment(raw, panel_sections=writer.panel_sections)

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
