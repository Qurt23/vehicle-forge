"""Synthetic fixtures only. No external reader or original game inputs needed."""
import io
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np
from gta5_archive import discover, rpf
from gta5_convert import models, resources, repair_normals, xml, write_glb
from glb_geometry import read_geometry_source


class ModImportTests(unittest.TestCase):
    def test_nested_dlc_and_editions(self):
        names = b"\0sample.yft\0"
        entries = struct.pack("<4I",0,0x7fffff00,1,1)
        entries += struct.pack("<4I",1+(16<<16),0x80000100,0xa0000000,0x20000000)
        data = struct.pack("<4sII4s",b"7FPR",2,len(names),b"OPEN")+entries+names
        data = data.ljust(512,b"\0")+bytes(16)
        nested = io.BytesIO()
        with zipfile.ZipFile(nested,"w") as archive:
            archive.writestr("dlc.rpf",data)
        with tempfile.TemporaryDirectory() as t:
            path = Path(t)/"mod.zip"
            with zipfile.ZipFile(path,"w") as archive:
                archive.writestr("legacy/sub.zip",nested.getvalue())
                for name in ("two","two_hi","three"):
                    archive.writestr(name+".yft",struct.pack("<4sI",b"RSC7",171)+name.encode())
            files = discover(path)
            choices = list(models(files))
            self.assertEqual([v for _,v in choices],["Legacy","Enhanced","Enhanced"])
            self.assertEqual(resources(files,choices[0][0])[0],"sample")
        with self.assertRaises(ValueError):
            list(rpf(data.replace(b"OPEN",b"LOCK")))

    def test_identical_replacement_alias_and_orphan_high(self):
        yft=struct.pack("<4sI",b"RSC7",162)+b"geometry"
        files={"addon/dlc.rpf/model.yft":yft,"addon/dlc.rpf/model_hi.yft":yft,
               "addon/dlc.rpf/vehicles.meta":b"<root/>","addon/dlc.rpf/model.ytd":b"paint",
               "replace/alias.yft":yft,"replace/alias.ytd":b"paint","replace/other_hi.yft":yft}
        self.assertEqual(list(models(files)),[("addon/dlc.rpf/model.yft","Legacy")])
        self.assertEqual(len(list(models(files,manual=True))),3)
        files["replace/alias.ytd"]=b"another livery"
        self.assertEqual(len(list(models(files))),2)

    def test_matching_dlc_editions(self):
        files={}
        for edition in (162,171):
            root=f"{edition}/dlc.rpf/"
            files[root+"car.yft"]=struct.pack("<4sI",b"RSC7",edition)
            for meta in ("vehicles.meta","carvariations.meta"):
                files[root+meta]=b"<root/>"
        self.assertEqual(list(models(files)),[("171/dlc.rpf/car.yft","Enhanced")])
        files["162/dlc.rpf/carvariations.meta"]=b"<other/>"
        self.assertEqual(len(list(models(files))),2)

    def test_shared_wheel_requires_matching_disc_and_scale_across_axles(self):
        from gta5_convert import wheel_instances
        names=["wheel_"+c for c in ("lf","rf","lr","rr")]
        row=xml(b'<Item><wheelScale value=".3"/><wheelScaleRear value=".3"/></Item>')
        discs={i:np.array([.241,.7,.7]) for i in range(4)}
        discs[3][0]=.24
        self.assertEqual(wheel_instances(names,{0:[1]},discs,row),{1:0,2:0,3:0})
        self.assertEqual(wheel_instances(names,{0:[1],2:[2]},discs,row),{1:0,3:2})
        self.assertEqual(wheel_instances(names,{0:[1]},discs,None),{1:0})
        discs[2][0]=.4
        self.assertNotIn(2,wheel_instances(names,{0:[1]},discs,row))
        row.find("wheelScaleRear").set("value",".4")
        self.assertEqual(wheel_instances(names,{0:[1]},discs,row),{1:0})

    def test_reject_traversal(self):
        with tempfile.TemporaryDirectory() as t:
            path = Path(t)/"mod.zip"
            with zipfile.ZipFile(path,"w") as archive:
                archive.writestr("../outside.ytd",b"test")
            with self.assertRaises(ValueError):
                discover(path)

    def test_associated_handling_and_dictionary(self):
        files = {"mod/car.yft":b"base","mod/car_hi.yft":b"high","mod/shared.ytd":b"texture",
                 "mod/vehicles.meta":b"<C><InitDatas><Item><modelName>CAR</modelName><txdName>shared</txdName><handlingId>H</handlingId></Item></InitDatas></C>",
                 "mod/handling.meta":b'<C><HandlingData><Item><handlingName>h</handlingName><fMass value="1700"/></Item></HandlingData></C>'}
        _,parts,_,handling = resources(files,"mod/car.yft")
        self.assertEqual(parts,{"model.yft":b"high","1.ytd":b"texture"})
        self.assertEqual(handling,{"fMass":1700})

    def test_source_paint_channels_and_glass(self):
        from gta5_convert import source_surface, variations
        files={"one/dlc.rpf/carvariations.meta":b"<C><variationData><Item><modelName>item</modelName><colors><Item><indices>134 2 0 0</indices></Item></colors></Item></variationData></C>"}
        self.assertEqual(variations(files,"one/dlc.rpf/a/item.yft","item")[0]["indices"],[134,2,0,0])
        self.assertEqual(variations(files,"two/dlc.rpf/a/item.yft","item"),[])
        shader=xml(b'<Item><Name>vehicle_paint1</Name><Parameters><Item name="matDiffuseColor" type="Vector" x="2" y="1" z="1" w="0"/><Item name="specularFalloffMult" type="Vector" x="50"/></Parameters></Item>')
        pbr={}
        mat={"extras":{},"pbrMetallicRoughness":pbr}
        source_surface(shader,mat,True,False)
        self.assertNotIn("baseColorFactor",pbr)
        self.assertEqual(mat["extras"]["paintSelector"]["x"],"2")
        self.assertAlmostEqual(pbr["roughnessFactor"],(2/52)**.25)
        shader.find("Parameters/Item").set("x","0.25")
        pbr["baseColorFactor"]=[1,1,1,.4]
        source_surface(shader,mat,False,True)
        self.assertEqual(pbr["baseColorFactor"],[.25,1,1,.4])

    def test_repair_only_invalid_normals(self):
        normals = np.array([[0.,0.,0.],[0.,1.,0.],[0.,0.,1.]])
        out = repair_normals(np.array([[0.,0.,0.],[1.,0.,0.],[0.,1.,0.]]),np.arange(3),normals)
        np.testing.assert_array_equal(out[0],[0,0,1])
        np.testing.assert_array_equal(out[1:],normals[1:])

    def test_serialized_glb(self):
        root = xml(b"""<Fragment><Drawable>
        <ShaderGroup><Shaders><Item><Name>vehicle_paint1</Name></Item></Shaders></ShaderGroup>
        <Skeleton><Bones><Item><Name>body</Name><Tag value="1"/><ParentIndex value="-1"/>
        <Translation x="0" y="0" z="0"/><Rotation x="0" y="0" z="0" w="1"/>
        <Scale x="1" y="1" z="1"/></Item></Bones></Skeleton>
        <DrawableModelsHigh><Item><HasSkin value="0"/><BoneIndex value="0"/><Geometries><Item>
        <ShaderIndex value="0"/><VertexBuffer><Layout><Position/><Normal/><TexCoord0/></Layout>
        <Data>0 0 0 0 0 0 0 0  1 0 0 0 0 1 1 0  0 1 0 0 0 1 0 1</Data></VertexBuffer>
        <IndexBuffer><Data>0 1 2</Data></IndexBuffer>
        </Item></Geometries></Item></DrawableModelsHigh></Drawable></Fragment>""")
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder/"textures.json").write_text("{}")
            dest = folder/"car.glb"
            write_glb(root,folder,dest,"car")
            doc,_ = read_geometry_source(dest)
            self.assertEqual(doc["accessors"][0]["min"],[0,0,-1])
            self.assertEqual(doc["nodes"][0]["name"],"body")
            self.assertEqual(doc["meshes"][0]["primitives"][0]["material"],0)

    def test_source_light_color_strength_and_channel_survive_glb(self):
        root = xml(b"""<Fragment><Drawable>
        <ShaderGroup><Shaders><Item><Name>vehicle_lightsemissive</Name><Parameters>
        <Item name="matDiffuseColor" type="Vector" x="0.5" y="0" z="0" w="0"/>
        <Item name="emissiveMultiplier" type="Vector" x="3" y="0" z="0" w="0"/>
        </Parameters></Item></Shaders></ShaderGroup>
        <Skeleton><Bones><Item><Name>body</Name><Tag value="1"/><ParentIndex value="-1"/>
        <Translation x="0" y="0" z="0"/><Rotation x="0" y="0" z="0" w="1"/>
        <Scale x="1" y="1" z="1"/></Item></Bones></Skeleton>
        <DrawableModelsHigh><Item><HasSkin value="0"/><BoneIndex value="0"/><Geometries><Item>
        <ShaderIndex value="0"/><VertexBuffer><Layout><Position/><Colour0/></Layout>
        <Data>0 0 0 255 255 255 3  1 0 0 255 255 255 3  0 1 0 255 255 255 3</Data></VertexBuffer>
        <IndexBuffer><Data>0 1 2</Data></IndexBuffer>
        </Item></Geometries></Item></DrawableModelsHigh></Drawable></Fragment>""")
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            (folder/"textures.json").write_text("{}")
            target=folder/"generic.glb"
            write_glb(root,folder,target,"generic")
            doc,_=read_geometry_source(target)
            primitive=doc["meshes"][0]["primitives"][0]
            self.assertEqual(primitive["extras"]["gta5LightChannel"],3)
            material=doc["materials"][primitive["material"]]
            self.assertEqual(material["emissiveFactor"],[.5,0,0])
            self.assertEqual(material["pbrMetallicRoughness"]["baseColorFactor"],[.5,0,0,1])
            self.assertEqual(material["extensions"]["KHR_materials_emissive_strength"]["emissiveStrength"],3)
            from automotive import plan
            self.assertEqual(plan(doc)[0]["emission"],[1.5,0,0])

    def test_channels_split_shared_light_shader(self):
        from gta5_convert import lamp_channels, lamp_role
        ids = np.repeat([1, 3, 5, 9, 12, 14],3)
        colours = np.column_stack((np.ones((len(ids),3)),ids))
        faces = np.arange(len(ids)).reshape(-1,3)
        channels = lamp_channels({"Colour0":colours},faces)
        self.assertEqual([lamp_role(v,True) for v in channels],
                         ["headlight","taillight","indicator","brakelight","reverse","daytime"])
        self.assertEqual(lamp_role(14,False),"")
        colours[0,3] = 4
        self.assertEqual(lamp_channels({"Colour0":colours},faces)[0],0)

    def test_neutral_mask_without_tinting_colored_lights(self):
        from PIL import Image
        from material_pixels import neutral_emission
        a = Image.new("RGBA",(20,20),(191,190,191,148))
        a.putpixel((0,0),(99,111,125,17))
        mask = neutral_emission(a)
        r,g,b,alpha=mask.split()
        self.assertEqual(r.tobytes(),g.tobytes())
        self.assertEqual(g.tobytes(),b.tobytes())
        self.assertEqual(alpha.tobytes(),a.getchannel("A").tobytes())
        for color in [(255,0,0),(220,140,10),(100,70,200),(190,200,212)]:
            self.assertIsNone(neutral_emission(Image.new("RGB",(8,8),color)))

    def test_dictionary_matches_selected_edition_and_package(self):
        key="a/dlc.rpf/item.yft"
        files={key:struct.pack("<4sI",b"RSC7",171),
               "a/dlc.rpf/item.ytd":struct.pack("<4sI",b"RSC7",13),
               "b/dlc.rpf/item.ytd":struct.pack("<4sI",b"RSC7",5)}
        self.assertEqual(resources(files,key)[1],{"model.yft":files[key]})

    def test_sibling_packages_and_shared_dictionary(self):
        import os
        from unittest.mock import patch
        files = {"multi/stream/sample.yft":b"RSC7"+struct.pack("<I",162),
                 "other/dlc.rpf/vehicles.meta":b"<Other/>",
                 "multi/vehicles.meta":b"<C><residentTxd>common</residentTxd></C>"}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"VEHICLE_FORGE_GTAV_TEXTURES":tmp}):
            root=Path(tmp)
            texture=b"RSC7"+struct.pack("<I",13)
            (root/"common.ytd").write_bytes(texture)
            (root/"other.ytd").write_bytes(b"RSC7"+struct.pack("<I",5))
            parts=resources(files,"multi/stream/sample.yft")[1]
            self.assertEqual(list(parts.values()),[files["multi/stream/sample.yft"],texture])

    def test_only_rank_known_unedited_channels(self):
        from vehicle_lighting import prefer_source_channels
        doc = {"asset":{"generator":"Vehicle Forge"}, "nodes":[{"mesh":0}],
               "meshes":[{"primitives":[{"material":i,"extras":{"gta5LightChannel":c}}
                                        for i,c in enumerate([9,11])]}],
               "materials":[{"name":"stop"},{"name":"third"}]}
        lamps={f"0:{i}:0":dict(role="brake",side="left",material=i) for i in range(2)}
        regions={k:[1,2,3] for k in lamps}
        rank=lambda manual,overrides:prefer_source_channels(doc,lamps,regions,manual,overrides)
        self.assertEqual(list(rank({},{})),["0:0:0"])
        self.assertEqual(rank({},{"third":"light"}),lamps)
        self.assertEqual(rank({"x":((0,1),1,[],{})},{}),lamps)
        doc["asset"].clear()
        self.assertEqual(rank({},{}),lamps)

    def test_wrapped_uv_mask_keeps_colored_regions(self):
        from PIL import Image
        from material_pixels import neutral_emission
        image = Image.new("RGBA",(32,32),(255,95,0,255))
        image.paste((140,143,145,128),(0,0,16,16))
        ix = np.arange(3)
        uv = np.array([[-.95,.05],[-.65,.05],[-.95,.35]])
        self.assertIsNotNone(neutral_emission(image,uv,ix))
        self.assertIsNone(neutral_emission(image,uv+[.5,0],ix))
