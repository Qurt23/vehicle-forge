import hashlib
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

from resource_packer import ResourcePacker


class ReferencePackaging(unittest.TestCase):
    def test_lossless_block_map(self):
        system = bytearray(48)
        struct.pack_into("<QQ", system, 0, 0, 0x50000010)
        system[24:26] = bytes([1, 1])
        archive = bytearray(16)
        manifest = {"streams": []}
        for body in (system, b"original graphic"):
            packed = zlib.compress(body)
            manifest["streams"].append(dict(offset=len(archive), stored=len(packed),
                    decoded=len(body), sha256=hashlib.sha256(body).hexdigest()))
            archive.extend(packed)
            archive.extend(bytes(-len(archive) % 16))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "reference"
            path.write_bytes(archive)
            output, v, p = ResourcePacker.from_archive(path, manifest, system)
            self.assertEqual((output, v, p), (archive[16:], 1, 1))
            _, members = ResourcePacker.extract_streams(path, manifest)
            virtual, physical, _, _ = ResourcePacker.reconstruct_sections(members, system)
            self.assertEqual((virtual, physical), (system, b"original graphic"))
            with self.assertRaises(ValueError):
                ResourcePacker.reconstruct_sections(members[::-1], system)
            manifest["streams"][1]["sha256"] = "0"*64
            with self.assertRaises(ValueError):
                ResourcePacker.from_archive(path, manifest, system)

    def test_stored_form(self):
        section = bytes(range(32))
        out = ResourcePacker.stored_rsc8(section, b"", 0)
        self.assertEqual(out[:16].hex(), "52534338411f00002400000001000000")
        self.assertEqual(out[16:], section)
        with self.assertRaises(ValueError):
            ResourcePacker.stored_rsc8(section, bytes(16), 0)


    def test_archive_version_and_both_sections(self):
        descriptor = {"isResource": True, "type": 3, "virtualDescriptor": 38,
                      "physicalDescriptor": 18, "entrySize": 48}
        virtual = bytes(range(32))
        physical = bytes(range(16))
        stored = ResourcePacker.stored_archive_reference(virtual, physical, descriptor, 98)
        self.assertEqual(stored[:16].hex(), "52534338621f00002600000012000000")
        self.assertEqual(stored[16:], virtual + physical)
        with self.assertRaises(ValueError):
            ResourcePacker.stored_archive_reference(virtual, physical, descriptor, 97)
        with self.assertRaises(ValueError):
            ResourcePacker.stored_archive_reference(virtual, physical[:-1], descriptor, 98)
