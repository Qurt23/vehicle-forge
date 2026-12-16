import json
from pathlib import Path
import struct
import tempfile
import unittest

from glb_geometry import compile_geometry, read_glb, rows

SOURCE = Path(__file__).with_name("procedural.glb")


class OriginalGeometry(unittest.TestCase):
    def test_native_buffers_resolve_and_meshlets_reproduce_input(self):
        doc, data = read_glb(SOURCE)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"geometry"
            records = compile_geometry(SOURCE,path)
            self.assertEqual(len(records),5)
            virtual, physical = (path/"descriptors.bin").read_bytes(),(path/"graphics.bin").read_bytes()
            def resolve(at,kind):
                zero,words,four,tag,flags,reserved,pointer=struct.unpack_from("<QIHHIIQ",virtual,at)
                self.assertEqual((zero,four,tag,reserved,pointer>>28),(0,4,kind,0,6))
                self.assertEqual(flags,{8:4992,9:5633}[kind])
                off=pointer&0xfffffff
                self.assertEqual(off%16,0)
                self.assertLessEqual(off+words*4,len(physical))
                return physical[off:off+words*4]
            model, = {r["modelRecord"] for r in records}
            def target(at):
                ptr, = struct.unpack_from("<Q",virtual,at)
                self.assertEqual(ptr >> 28,5)
                return ptr & 0xfffffff
            array, materials = target(model), target(model+0x18)
            self.assertEqual(struct.unpack_from("<HH",virtual,model+8),(5,5))
            for i, record in enumerate(records):
                geom = target(array + 8*i)
                self.assertEqual(geom,record["geometryRecord"])
                self.assertEqual(target(geom+8),record["vertexDescriptor"])
                self.assertEqual(target(target(geom+0x40)),record["indexDescriptor"])
                self.assertEqual(struct.unpack_from("<H",virtual,materials+2*i)[0],record["material"] or 0)
                vb=resolve(record["vertexDescriptor"],9)
                ib=resolve(record["indexDescriptor"],8)
                self.assertEqual(struct.unpack_from("<I",vb)[0],0x4042)
                n,_,tri_count,remap_count=struct.unpack_from("<HHII",ib)
                remap_start=12+n*16+tri_count*4
                remap=struct.unpack_from(f"<{remap_count}H",ib,remap_start)
                got=[]
                for t in range(tri_count):
                    word=struct.unpack_from("<I",ib,12+n*16+t*4)[0]
                    local_start=struct.unpack_from("<H",ib,16+(word>>21)*16)[0]
                    got.extend(remap[local_start+((word>>shift)&127)] for shift in (0,7,14))
                prim=doc["meshes"][record["mesh"]]["primitives"][record["primitive"]]
                positions=rows(doc,data,prim["attributes"]["POSITION"],"VEC3",(5126,))
                self.assertEqual(got,list(range(len(positions))))
            self.assertEqual(sum(r["indexCount"]//3 for r in records),252)

    def test_external_gltf_matches_glb(self):
        doc, data = read_glb(SOURCE)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/"vehicle data.bin").write_bytes(data)
            doc["buffers"][0]["uri"] = "vehicle%20data.bin"
            source = root/"vehicle.gltf"
            source.write_text(json.dumps(doc))
            compile_geometry(source, root/"external")
            compile_geometry(SOURCE, root/"embedded")
            for name in ("geometry.json", "graphics.bin", "descriptors.bin"):
                self.assertEqual((root/"external"/name).read_bytes(), (root/"embedded"/name).read_bytes())
            doc["buffers"][0]["uri"] = "../outside.bin"
            source.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError, "Unsafe external asset path"):
                compile_geometry(source, root/"invalid")
