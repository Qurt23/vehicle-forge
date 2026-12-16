"""Check packed positions against the source GLB and the documented lane layout."""
import json
from pathlib import Path
import struct
import unittest
from position_buffer import encode_positions


class ProceduralPositions(unittest.TestCase):
    def test_source_geometry(self):
        path = Path(__file__).with_name("procedural.glb")
        blob = path.read_bytes()
        length, = struct.unpack_from("<I", blob, 12)
        doc = json.loads(blob[20:20+length])
        binary = memoryview(blob)[28+length:]
        total = 0
        for mesh in doc["meshes"]:
            for primitive in mesh["primitives"]:
                acc = doc["accessors"][primitive["attributes"]["POSITION"]]
                view = doc["bufferViews"][acc["bufferView"]]
                self.assertEqual((acc["componentType"], acc["type"]), (5126, "VEC3"))
                start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
                points = [struct.unpack_from("<3f", binary, start + i * view.get("byteStride", 12))
                          for i in range(acc["count"])]
                record, packed = encode_positions(points)
                params = struct.unpack("<3fI4f", record)
                self.assertEqual(params[-1], 4)
                axes = ((2,1,0), (2,0,1), (0,1,2))[params[3]]
                self.assertEqual(len(packed), len(points)*8)
                for i, point in enumerate(points):
                    v = packed[i*8:i*8+8]
                    q = [int.from_bytes(v[1:4], "little"), int.from_bytes(v[:1]+v[4:6], "little"),
                         int.from_bytes(v[6:], "little")]
                    for lane, axis in enumerate(axes):
                        recovered = params[lane] + q[lane]*params[4+lane]
                        self.assertAlmostEqual(recovered, point[axis], delta=params[4+lane]+1e-7)
                total += len(points)
        self.assertEqual(total, 756)
