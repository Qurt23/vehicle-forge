import struct
import unittest
from startup_family import disable_native_plate, hash32, native_plate_parts, PLATE_GROUP


class PlatePolicy(unittest.TestCase):
    def test_only_addon_definition_plate_field_changes(self):
        stock = bytearray(256)
        struct.pack_into("<Q",stock,48,0x50000000+80)
        struct.pack_into("<H",stock,74,1)
        struct.pack_into("<I",stock,80,0xacaf8d56)
        struct.pack_into("<QH",stock,88,0x50000000+112,4)
        struct.pack_into("<I",stock,160,3)
        struct.pack_into("<I",stock,168,hash32("VPT_NONE"))
        struct.pack_into("<4I",stock,192,hash32("plateType"),564,0x62,0xacaf8d56)
        original=bytes(stock)
        for value in (0,1,2,3):
            donor=bytearray(1152)
            struct.pack_into("<I",donor,564,value)
            addon=donor.copy()
            disable_native_plate(stock,addon)
            self.assertEqual(addon[:564],donor[:564])
            self.assertEqual(addon[568:],donor[568:])
            self.assertEqual(struct.unpack_from("<I",addon,564)[0],3)
            self.assertEqual(bytes(stock),original)
        stock[168]=0
        with self.assertRaisesRegex(ValueError,"no-plate enum"):
            disable_native_plate(stock,addon)

    def test_native_variants_discovered_from_shared_plate_group(self):
        stock = bytearray(160)
        table = [(0x3aace08d, 128, 0x50000000), (0x6442e507, 32, 0x50000080)]
        struct.pack_into("<I", stock, 0, PLATE_GROUP)
        struct.pack_into("<IIQ", stock, 8, 3, 3, 2)
        struct.pack_into("<I", stock, 64, 0x12345678)
        struct.pack_into("<IIQ", stock, 72, 1, 1, (24 << 20) | 2)
        struct.pack_into("<IfIfIfIf", stock, 128, 11, 40., 22, 50., hash32("null"), 10., 33, 100.)
        original = bytes(stock)
        self.assertEqual(native_plate_parts(stock, table), {11, 22})
        self.assertEqual(bytes(stock), original)
        struct.pack_into("<I", stock, 152, 11)
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            native_plate_parts(stock, table)
