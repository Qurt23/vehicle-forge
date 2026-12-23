"""Source preview checks that run without a display or native game resources."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

import main
from preview_renderer import Preview, coords, decode
from viewport import scene


class PreviewTests(unittest.TestCase):
    def test_normalized_interleaved_secondary_uv_and_transform(self):
        blob = bytes([0,255,42,42,255,0,42,42])
        doc = {"accessors":[dict(bufferView=0, type="VEC2", componentType=5121,
                                 count=2, normalized=True)],
               "bufferViews":[dict(buffer=0,byteLength=8,byteStride=4)]}
        ref = dict(extensions={"KHR_texture_transform":dict(texCoord=1,scale=[2,1],
                                                            rotation=np.pi/2,offset=[.5,.25])})
        uv = coords(doc,blob,{"TEXCOORD_1":0},ref,2)
        np.testing.assert_allclose(uv,[[-.5,.25],[.5,2.25]],atol=1.e-6)
        with self.assertRaisesRegex(ValueError,"missing TEXCOORD_1"):
            coords(doc,blob,{"TEXCOORD_0":0},ref,2)
        with self.assertRaisesRegex(ValueError,"invalid vertex stream"):
            coords(doc,blob,{"TEXCOORD_1":0},ref,3)

    def test_image_origin_alpha_and_containment(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            image = Image.new("RGBA",(1,2))
            image.putdata([(255,0,0,17),(0,255,0,255)])
            image.save(root/"my color.png")
            pixels = decode(root/"x.gltf",{},b"",{"uri":"my%20color.png"},256)
            self.assertEqual(pixels.getpixel((0,0)),(255,0,0,17))
            with self.assertRaises(ValueError):
                decode(root/"x.gltf",{},b"",{"uri":"%2e%2e/file.png"},256)

    def test_mirrored_instances_keep_primitive_assignments(self):
        doc,blob = main.read_geometry_source(main.ROOT/"tests/fixtures/panel_vehicle/panel_vehicle.glb")
        doc["nodes"] = [{"mesh":0},{"mesh":0,"scale":[-1,1,1]}]
        doc["scenes"] = [{"nodes":[0,1]}]
        doc["scene"] = 0
        parts,_ = scene(doc,blob,{},0)
        self.assertEqual(len(parts.source),len(parts))
        half = len(parts)//2
        for a,b in zip(parts[:half],parts[half:]):
            self.assertEqual(a[:2],b[:2])
            np.testing.assert_array_equal(a[-1].reshape(-1,3)[:,[0,2,1]],b[-1].reshape(-1,3))

    def test_fitted_tiers_keep_disconnected_trim_and_node_keys(self):
        from vehicle_scene import IDENTITY
        # Both separate faces share grid cells but have no edge between them.
        points=np.array([[0,0,0],[1,0,0],[0,1,0],
                         [0,0,.001],[1,0,.001],[0,1,.001]],dtype="<f4")
        doc=dict(meshes=[dict(primitives=[dict(attributes={"POSITION":0})])],
                 accessors=[dict(count=6,bufferView=0,type="VEC3",componentType=5126)],
                 bufferViews=[dict(buffer=0,byteLength=points.nbytes)])
        with patch("viewport.reference_data.reference",return_value=(None,dict(wheel_mounts=[]))), \
             patch("viewport.scene_instances",return_value=[(0,IDENTITY,None,4)]) as instances:
            for tier in (1,2,3):
                keys=[]
                parts,_=scene(doc,points.tobytes(),{"wheel_source":"native"},tier,keys=keys)
                self.assertEqual(keys,[(4,0)])
                np.testing.assert_array_equal(parts[0][-1],np.arange(6))
                self.assertTrue(instances.call_args.kwargs["with_node"])

    def test_fitted_wheel_uses_original_selector_after_guide_filter(self):
        from vehicle_scene import IDENTITY
        from wheel_assembly import WheelPlan
        points=np.array([[0,0,0],[.001,0,0],[0,.001,0]],dtype="<f4")
        prim=dict(attributes={"POSITION":0})
        doc=dict(meshes=[dict(primitives=[prim,prim],_source_primitives=[1,3])],
                 accessors=[dict(count=3,bufferView=0,type="VEC3",componentType=5126)],
                 bufferViews=[dict(buffer=0,byteLength=points.nbytes)])
        ref=dict(wheel_mounts=[dict(bone="wheel_rr",centre=[0,0,0])])
        with patch("viewport.reference_data.reference",return_value=(None,ref)), \
             patch("viewport.scene_instances",return_value=[(0,IDENTITY,"rr",5)]), \
             patch("wheel_assembly.plan",return_value=WheelPlan(("rims",),{(5,3):"wheel"})):
            keys=[]
            parts,_=scene(doc,points.tobytes(),{"wheel_source":"imported"},3,keys=keys)
            self.assertEqual(keys,[(5,1)])  # compact editor index, original wheel ID 3
            np.testing.assert_array_equal(parts[0][-1],[0,1,2])

    def test_invalidate_only_affected_texture_variants(self):
        renderer = Preview.__new__(Preview)
        renderer.textures = {"linear":1,"srgb":2,"other":3}
        renderer.external = {"changed":{"linear","srgb"}}
        renderer.sizes = {"linear":10,"srgb":10,"other":20}
        renderer.bytes = 40
        with patch("preview_renderer.g.glDeleteTextures") as release:
            renderer.invalidate(["changed"])
        self.assertEqual(release.call_count,2)
        self.assertEqual(renderer.textures,{"other":3})
        self.assertEqual(renderer.bytes,20)
