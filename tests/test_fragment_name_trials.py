import struct
import unittest

from fragment_name_trials import compare_pair
from fragment_names import drawable_name_field, name_fields
from resource_packer import ResourcePacker


class NameVariants(unittest.TestCase):
    def test_exactly_one_decoded_name_changes(self):
        virtual = bytearray(1024)
        for field,target in ((8,0x60),(0x10,0x100),(0x18,0x180),
                             (0xa8,0x280),(0x118,0x280),(0x228,0x2a0)):
            struct.pack_into("<Q",virtual,field,0x50000000+target)
        virtual[0x68:0x6a]=bytes((1,1))
        virtual[0x280:0x284]=b"ref\0"
        virtual[0x2a0:0x2a8]=b"ref.#ft\0"
        original=ResourcePacker.stored_vehicle_fragment(virtual,bytes(range(16)))
        variants, manifest = compare_pair(original,"ref","user_vehicle")
        expected = [("ref","ref"),("user_vehicle","ref"),("user_vehicle","user_vehicle")]
        for (root,drawable),data in zip(expected,variants,strict=True):
            section=data[16:-16]
            self.assertEqual(root,name_fields(section)[0])
            self.assertEqual(drawable,drawable_name_field(section)[0])
            self.assertEqual(data[-16:],bytes(range(16)))
        for (start,stop),a,b in zip(manifest["containerNameRanges"],variants[:-1],variants[1:],strict=True):
            self.assertEqual(a[:start],b[:start])
            self.assertEqual(a[stop:],b[stop:])
            self.assertNotEqual(a[start:stop],b[start:stop])
