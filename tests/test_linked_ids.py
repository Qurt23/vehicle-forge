import struct
import unittest

import project
from startup_family import linked_id, hash32


class LinkedIds(unittest.TestCase):
    def test_existing_identity_and_collision_retry(self):
        name = "vehicle_2020_orbit_comet_s"
        key = 0x6ced5fc8
        first = 0xd98b63a0
        self.assertEqual(linked_id(b"", name, key, {}, set()), first)
        stock = b"abc" + struct.pack("<I", first)
        second = hash32(f"{name}_{key:08x}_1")
        ids = {}
        self.assertEqual(linked_id(stock, name, key, ids, set()), second)
        self.assertEqual(ids[key], second)
        with self.assertRaisesRegex(ValueError, "duplicate donor"):
            linked_id(stock, name, key, ids, set())
        other = linked_id(stock, name, key, {}, {second})
        self.assertNotIn(other, (0, first, second))
        self.assertEqual(linked_id(stock, name, key, {1: second}, set()), other)
