import struct
import unittest
from types import SimpleNamespace
from plate_attachments import EMPTY, lookup, suppress, without_keys
from vehicle_skeleton import bone_name_hash, joint_tag


class PlateAttachmentLookup(unittest.TestCase):
    def test_removal_preserves_colliding_names_and_wraparound(self):
        rows = [(22, 4), (EMPTY, 0), (EMPTY, 0), (EMPTY, 0),
                (EMPTY, 0), (EMPTY, 0), (14, 2), (6, 3)]
        result = without_keys(rows, {14, 6})
        self.assertIsNone(lookup(result, 14))
        self.assertIsNone(lookup(result, 6))
        self.assertEqual(lookup(result, 22), 4)
        self.assertEqual(lookup(rows, 14), 2)

    def test_rejects_unreachable_key(self):
        rows = [(EMPTY, 0), (2, 1), (EMPTY, 0), (EMPTY, 0)]
        with self.assertRaisesRegex(ValueError, "Unreachable"):
            without_keys(rows, {2})

    def test_suppress_leaves_joint_indices_and_unrelated_lookups_intact(self):
        names = ["chassis", "plate_r", "steeringwheel"]
        v = bytearray(512)
        skeleton, table, descriptors = 32, 144, 208
        struct.pack_into("<II", v, skeleton + 24, 8, 6)
        rows = [(EMPTY, 0)] * 8
        for index, name in enumerate(names):
            name_hash = bone_name_hash(name.encode("ascii"))
            tag = joint_tag(name)
            struct.pack_into("<I", v, descriptors + index * 80 + 28, name_hash)
            struct.pack_into("<H", v, descriptors + index * 80 + 74, tag)
            for key in (name_hash, tag):
                slot = key & 7
                while rows[slot][0] != EMPTY:
                    slot = (slot + 1) & 7
                rows[slot] = (key, index)
        v[table:table + 64] = b"".join(struct.pack("<II", *row) for row in rows)
        fragment = SimpleNamespace(v=v, draw=0, ptr={24: skeleton, skeleton + 32: table,
                                                    skeleton + 40: descriptors}.__getitem__)
        original = bytes(v)
        bones = [dict(name=name, index=i) for i, name in enumerate(names)]
        self.assertEqual(suppress(fragment, bones), 2)
        current = list(struct.iter_unpack("<II", v[table:table + 64]))
        for name, expected in zip(names, (0, None, 2)):
            self.assertEqual(lookup(current, bone_name_hash(name.encode("ascii"))), expected)
            self.assertEqual(lookup(current, joint_tag(name)), expected)
        self.assertEqual(v[descriptors:], original[descriptors:])
        self.assertEqual(struct.unpack_from("<I", v, skeleton + 28)[0], 4)
