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
                    archive.writestr(name+".yft",struct.pack("<4sI",b"RSC7",171))
            files = discover(path)
            choices = list(models(files))
            self.assertEqual([v for _,v in choices],["Legacy","Enhanced","Enhanced"])
            self.assertEqual(resources(files,choices[0][0])[0],"sample")
        with self.assertRaises(ValueError):
            list(rpf(data.replace(b"OPEN",b"LOCK")))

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
