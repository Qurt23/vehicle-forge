"""Regression tests for material-dependent use of native vertex slot 1."""
import os
from pathlib import Path
import struct
import unittest

from complex_drawable import DrawableWriter
from glb_geometry import vertex_colours
from reference_data import extract
from reference_fragment import ReferenceFragment, PHYSICAL, VIRTUAL


class OpaqueInputs(unittest.TestCase):
    def test_select_complete_template_without_unrelated_detail(self):
        from native_materials import select_template
        def candidate(*keys):
            return dict(name_hash="412da645",textures=[dict(param_hash=k) for k in keys])
        required=("c8e8c282","c6f46e79","1e77bf4c")
        dashboard=candidate(*required,"7485dafb","cc155f4b")
        neutral=candidate(*required,"7485dafb")
        partial=candidate(*required[:2])
        for order in ([dashboard,partial,neutral],[neutral,dashboard,partial]):
            self.assertIs(select_template(order,"412da645"),neutral)
        with self.assertRaisesRegex(ValueError,"sampler"):
            select_template([partial],"412da645")

    def test_untextured_paint_and_glb_do_not_sample_dashboard_normals(self):
        from native_materials import MaterialCompiler, solid_png, parameter_hash
        from tempfile import TemporaryDirectory
        directory = os.getenv("FORGE_TEST_PHOENIX_DIR")
        if not directory:
            self.skipTest("set FORGE_TEST_PHOENIX_DIR to inspect the stock shader bindings")
        encoder = Path(__file__).resolve().parents[1]/"tools"/"vehicle-texture-dictionary.exe"
        if os.environ.get("FORGE_TEST_ENCODER"):
            from tools import setup_sources
            encoder = Path(os.environ["FORGE_TEST_ENCODER"]).resolve(strict=True)
            self.assertEqual(setup_sources.digest(encoder),
                             setup_sources.LOCAL_BUILDS.get(setup_sources.build_id()))
        if not encoder.exists():
            self.skipTest("requires native texture encoder")
        for suffix in ("_hi","_mid"):
            path=Path(directory)/("phoenix"+suffix+".zft")
            drawable=extract(path)["drawable"]
            f=ReferenceFragment(path)
            with TemporaryDirectory() as work:
                compiler=MaterialCompiler(f,drawable,Path(work),encoder)
                mats=[dict(name="body",extras=dict(sourceShader="vehicle_paint1")),dict(name="opaque"),
                      dict(name="base",normalTexture=dict(index=0,scale=.35))]
                (Path(work)/"normal.png").write_bytes(solid_png([148,118,249,255]))
                base=compiler.compile(dict(materials=mats,textures=[dict(source=0)],
                                           images=[dict(path="normal.png")]),Path(work))
                flat=compiler.texture(solid_png([128,128,0,255]),True,True)
                for i,donor in enumerate(compiler.templates):
                    shader=f.ptr(f.ptr(f.group+16)+8*(base+i))
                    t,=[t for t in donor["textures"] if t["param_hash"]=="1e77bf4c"]
                    obj=f.ptr(f.ptr(shader+16)+8*t["param"])
                    self.assertNotEqual(obj,f.ptr(f.ptr(donor["record_off"]+16)+8*t["param"]))
                    self.assertEqual(obj==flat,i<2)
                    c,=[c for c in donor["constants"] if int(c["hash"],16)==parameter_hash("bumpiness")]
                    ids=sorted({v["buffer"] for v in donor["constants"]})
                    pointer=f.ptr(f.ptr(shader+8)+8*ids.index(c["buffer"]))+c["offset"]
                    self.assertAlmostEqual(struct.unpack_from("<f",f.v,pointer)[0],0. if i<2 else .35)

    def test_linear_colour_with_interleaved_accessor(self):
        for kind,fmt,high in ((5121,"B",255),(5123,"H",65535),(5126,"f",1.)):
            record = struct.pack("<4"+fmt,high,0,high,0)
            a = dict(bufferView=0,componentType=kind,type="VEC3",count=2,normalized=kind!=5126)
            view = dict(buffer=0,byteLength=2*len(record),byteStride=len(record))
            doc = dict(bufferViews=[view],accessors=[a])
            self.assertEqual(vertex_colours(doc,record*2,0,2),[bytes([255,0,255,255])]*2)
            with self.assertRaises(ValueError):
                vertex_colours(doc,record*2,0,3)
            a["normalized"]=kind==5126
            with self.assertRaises(ValueError):
                vertex_colours(doc,record*2,0,2)

    def test_shader_selects_colour_not_first_body_part_mask(self):
        directory = os.getenv("FORGE_TEST_PHOENIX_DIR")
        if not directory:
            self.skipTest("set FORGE_TEST_PHOENIX_DIR to read the stock vertex formats")
        for suffix in ("_hi","_mid",""):
            path = Path(directory)/("phoenix"+suffix+".zft")
            shaders = extract(path)["drawable"]["shaders"]
            f = ReferenceFragment(path)
            writer = DrawableWriter(f,0)
            control = writer.channels[1][3]*3
            def output(slot,uv):
                geom,*_ = writer.encode_section(([(0,0,0),(1,0,0),(0,1,0)],[(0,0,1)]*3,
                                                 uv,[0,1,2],0,slot))
                vb = f.ptr(geom-VIRTUAL+8)
                start = struct.unpack_from("<Q",f.v,vb+24)[0]-PHYSICAL
                word, = struct.unpack_from("<I",f.p,start+4)
                self.assertEqual(word&255,0x26)
                pos = start+2*(word>>8)
                return f.p[pos:pos+12]
            self.assertEqual(output(0,{}),control)
            for i,s in enumerate(shaders):
                if s["name_hash"]=="412da645":
                    self.assertNotEqual(control,bytes([255])*12)
                    self.assertEqual(output(i,{}),bytes([255])*12)
                    rgba = [bytes([v,5,11,255]) for v in (1,32,128)]
                    self.assertEqual(output(i,{"COLOR_0":rgba}),b"".join(rgba))
