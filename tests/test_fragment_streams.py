import json
from pathlib import Path
import struct
import unittest

from audit_fragment_attributes import normal_direction
from fragment_names import name_fields, write_fragment_name
from vertex_attributes import encode_shading_streams


class FragmentStreams(unittest.TestCase):
    def test_procedural_shading(self):
        blob = (Path(__file__).with_name("procedural.glb")).read_bytes()
        length, = struct.unpack_from("<I", blob, 12)
        doc = json.loads(blob[20:20+length])
        binary = blob[28+length:]
        total=0
        for primitive in doc["meshes"][0]["primitives"]:
            def rows(semantic, fmt):
                accessor = doc["accessors"][primitive["attributes"][semantic]]
                view = doc["bufferViews"][accessor["bufferView"]]
                start = view["byteOffset"]
                return list(struct.iter_unpack(fmt, binary[start:start+view["byteLength"]]))
            normals, tangents, uv = rows("NORMAL","<3f"),rows("TANGENT","<4f"),rows("TEXCOORD_0","<2f")
            streams = encode_shading_streams(normals,tangents,uv,[0]*len(normals),uv_format=0x42)
            self.assertEqual(list(struct.iter_unpack("<ff",streams[3])),uv)
            for i,((word,), (x,y,z)) in enumerate(zip(struct.iter_unpack("<I",streams[2]),normals,strict=True)):
                recovered=normal_direction(word)
                self.assertGreater(sum(a*b for a,b in zip(recovered,(x,-z,y))), .99999)
                packed, = struct.unpack_from("<I",streams[11],i*4)
                t=[((packed>>s &1023)/511.5-1) for s in (0,10,20)]
                tx,ty,tz,sign=tangents[i]
                self.assertEqual(-1 if packed>>31 else 1,sign)
                for a,b in zip(t,(tx,-tz,ty)):
                    self.assertAlmostEqual(a,b,delta=.001)
            total += len(normals)
        self.assertEqual(total,756)

    def test_name_layout(self):
        system=bytearray(512)
        for field,target in [(0x10,0xc0),(0xa8,0x100),(0xd8,0x100)]:
            struct.pack_into("<Q",system,field,0x50000000+target)
        system[0x100:0x104]=b"old\0"
        output=write_fragment_name(system,"old","new_vehicle",string_offset=320,reserved_size=12)
        self.assertEqual(name_fields(output),("new_vehicle",(0xa8,0xd8)))
        self.assertEqual(system[320:332],bytes(12))
        with self.assertRaises(ValueError):
            write_fragment_name(system,"old","new_vehicle",string_offset=320,reserved_size=11)
        struct.pack_into("<Q",system,0xd8,0x50000110)
        with self.assertRaises(ValueError):
            name_fields(system)
