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
