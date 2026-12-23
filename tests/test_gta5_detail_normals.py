"""Verify the UV0 detail normal fallback through a synthetic GTA V fragment."""
import io
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from glb_geometry import read_geometry_source
from gta5_convert import write_glb, xml
from gta5_surface import normal_xy
from material_sources import image_bytes


class DetailNormalTests(unittest.TestCase):
    def convert(self, *, kind="vehicle_detail2", sampler="DetailSampler", primary=None,
                spec_alpha=255, strength=2, scale=1, uv=True, flat=False, packed=False):
        root = xml(b"""<Fragment><Drawable><ShaderGroup><Shaders><Item>
          <Name>vehicle_detail2</Name><Parameters>
          <Item type="Texture" name="DetailSampler"><Name>fine</Name></Item>
          <Item type="Texture" name="SpecSampler"><Name>spec</Name></Item>
          <Item type="Vector" name="detailSettings" x="5" y="2" z="1" w="1"/>
          </Parameters></Item></Shaders></ShaderGroup>
          <Skeleton><Bones><Item><Name>body</Name><Tag value="1"/><ParentIndex value="-1"/>
          <Translation x="0" y="0" z="0"/><Rotation x="0" y="0" z="0" w="1"/>
          <Scale x="1" y="1" z="1"/></Item></Bones></Skeleton>
          <DrawableModelsHigh><Item><HasSkin value="0"/><BoneIndex value="0"/><Geometries><Item>
          <ShaderIndex value="0"/><VertexBuffer><Layout><Position/><Normal/><TexCoord0/></Layout>
          <Data>0 0 0 0 0 1 0 0   1 0 0 0 0 1 1 0   0 1 0 0 0 1 0 1</Data></VertexBuffer>
          <IndexBuffer><Data>0 1 2</Data></IndexBuffer>
          </Item></Geometries></Item></DrawableModelsHigh></Drawable></Fragment>""")
        root.find(".//Shaders/Item/Name").text = kind
        params = root.find(".//Parameters")
        params[0].set("name",sampler)
        params[2].attrib.update(y=str(strength),z=str(scale))
        if primary:
            bump = xml(b'<Item type="Texture" name="BumpSampler"><Name/></Item>')
            bump.find("Name").text = primary
            params.append(bump)
        if not uv:
            root.find(".//TexCoord0").tag = "TexCoord1"
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            images = {"spec":Image.new("RGBA",(4,4),(24,38,33,255)),
                      "fine":Image.new("RGBA",(4,4),(120,135,255,255)),
                      "bump":Image.new("RGBA",(4,4),(104,114,250,255))}
            images["spec"].putpixel((3,2),(24,38,33,spec_alpha))
            if not flat:
                images["fine"].putpixel((0,1),(182,129,244,10 if packed else 255))
            for name,image in images.items():
                image.save(folder/(name+".png"))
            (folder/"textures.json").write_text(json.dumps({k:k+".png" for k in images}))
            path = folder/"test.glb"
            write_glb(root,folder,path,"test")
            doc,data = read_geometry_source(path)
            mat, = doc["materials"]
            binding = mat["extras"]["samplerBindings"]["detailsampler"]
            def png(i):
                return image_bytes(path,doc,data,doc["images"][doc["textures"][i]["source"]])[0]
            if "textureIndex" in binding:
                with Image.open(io.BytesIO(png(binding["textureIndex"]))) as retained:
                    self.assertEqual(retained.tobytes(),images["fine"].tobytes())
            encoded = normal_xy(png(mat["normalTexture"]["index"])) if "normalTexture" in mat else None
            return mat,binding,encoded

    def test_primary_detail_reaches_linear_xy_for_both_parameter_names(self):
        for kind,sampler in [("vehicle_detail2","DetailSampler"),("vehicle_detail","DetailTex")]:
            with self.subTest(kind=kind):
                m,b,png = self.convert(kind=kind,sampler=sampler)
                self.assertEqual(b["status"],"bound")
                self.assertEqual(b["target"],"normalTexture")
                self.assertIn("Secondary frequency",b["approximation"])
                self.assertEqual(m["normalTexture"],{"index":b["textureIndex"]})
                self.assertEqual(m["extras"]["vectors"]["detailSettings"]["y"],"2")
                with Image.open(io.BytesIO(png)) as image:
                    self.assertEqual(image.getpixel((0,1)),(182,129,0,255))

    def test_never_replace_authored_bump_or_its_coordinates(self):
        mat,binding,png = self.convert(primary="bump")
        self.assertEqual(binding["status"],"retained")
        self.assertNotEqual(binding["textureIndex"],mat["normalTexture"]["index"])
        self.assertNotIn("extensions",mat["normalTexture"])
        with Image.open(io.BytesIO(png)) as image:
            self.assertEqual(image.getpixel((0,1)),(104,114,0,255))

    def test_unsupported_detail_images_remain_available_without_false_binding(self):
        for opts in (dict(spec_alpha=0),dict(strength=0),dict(scale=2),dict(uv=False),
                     dict(primary="absent"),dict(flat=True),dict(packed=True)):
            with self.subTest(opts=opts):
                m,b,png = self.convert(**opts)
                self.assertEqual(b["status"],"retained")
                self.assertIn("textureIndex",b)
                self.assertTrue(b["reason"])
                self.assertIsNone(png)

    def test_other_shader_families_are_unchanged(self):
        _,binding,png = self.convert(kind="vehicle_mesh")
        self.assertEqual(binding["status"],"unused")
        self.assertIsNone(png)
