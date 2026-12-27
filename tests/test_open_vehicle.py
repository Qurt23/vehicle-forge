"""Generated OPEN records only. No external reader, game or network required."""
import hashlib
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import zlib

from PIL import Image

from gta5_convert import convert
from gta5_records import Resource, Dictionaries
from native_materials import parameter_hash
from tools import bootstrap, reader_policy, setup_sources as compiler
from vehicle_runtime import player


class Record:
    def __init__(self):
        self.data = bytearray(8192)

    def put(self, pos, fmt, *values):
        struct.pack_into("<"+fmt, self.data, pos, *values)

    def ref(self, pos, value):
        self.put(pos, "Q", 0x50000000+value)

    def vector(self, pos, table, item):
        self.ref(pos, table)
        self.put(pos+8, "HH", 1, 1)
        self.ref(table, item)

    def resource(self, version):
        return struct.pack("<4sIII",b"RSC7",version,1 << 17,0)+zlib.compress(self.data,wbits=-15)


def triangle(enhanced, invalid_index=False):
    a = Record()
    a.ref(0x30,512)
    a.ref(512+16,768)
    a.vector(768+16,840,928)
    key = parameter_hash("vehicle_paint1")
    if enhanced:
        a.put(928,"I",key)
        a.ref(928+32,1000)
        a.put(1000,"BB2xB",1,0,1)
        a.put(1008,"II",0xc194ef36,(16 << 20) | 3)
        a.ref(936,1024)
        a.ref(1024,1064)
    else:
        a.ref(928,1000)
        a.put(936,"I4xB",key,1)
        a.put(1000,"B",1)
        a.ref(1008,1064)
        a.put(1032,"I",parameter_hash("matDiffuseColor"))
    a.put(1064,"4f",2,1,1,0)
    a.ref(512+24,1104)
    a.ref(1104+32,1232)
    a.put(1104+94,"H",1)
    a.put(1232,"4f",0,0,0,1)
    a.put(1232+32,"3f",1,1,1)
    a.put(1232+50,"h",-1)
    a.ref(1232+56,1360)
    a.put(1360,"8s",b"chassis")
    a.ref(512+80,1440)
    a.vector(1440,1464,1504)
    a.vector(1512,1576,1632)
    a.ref(1504+32,1600)
    a.ref(1632+24,1792)
    a.ref(1632+56,1920)
    if enhanced:
        a.put(1800,"IH",3,12)
        a.ref(1792+24,3072)
        a.ref(1792+56,2048)
        a.put(2048+260,"B",6)
        a.put(1928,"IH",3,2)
        a.ref(1920+24,3200)
    else:
        a.put(1800,"H",12)
        a.put(1792+24,"I",3)
        a.ref(1792+32,3072)
        a.ref(1792+48,2048)
        a.put(2048,"I4xQ",1,6)
        a.put(1928,"I",3)
        a.ref(1920+16,3200)
    a.put(3072,"9f",0,0,0,1,0,0,0,1,0)
    a.put(3200,"3H",0,1,3 if invalid_index else 2)
    a.ref(0x110,4000)
    a.put(0x118,"H",1)
    a.put(4116,"3f",1,2,3)
    return a.resource(171 if enhanced else 162)


class ResourceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def test_both_editions_convert_without_external_programs(self):
        for enhanced in (False,True):
            with self.subTest(enhanced=enhanced), patch("subprocess.run") as run:
                self.assertTrue(reader_policy.included())
                dest = self.root/f"{enhanced}.glb"
                convert({"demo.yft": triangle(enhanced)},"demo.yft",dest)
                run.assert_not_called()
                data = dest.read_bytes()
                d = json.loads(data[20:20+struct.unpack_from("<I",data,12)[0]])
                self.assertEqual(d["nodes"][0]["name"],"chassis")
                self.assertEqual(d["materials"][0]["extras"]["sourceShader"],"vehicle_paint1")
                self.assertEqual(d["materials"][0]["extras"]["vectors"]["matDiffuseColor"]["x"],"2.0")
                self.assertEqual(d["extras"]["sourceLights"][0]["Direction"]["y"],"2.0")
                self.assertEqual(d["extras"]["sourceLODs"]["High"],1)

    def test_texture_channels_and_safe_names(self):
        for enhanced in (False,True):
            f = Record()
            f.vector(48,96,256)
            f.ref(296,512)
            f.put(512,"12s",b"../outside")
            if enhanced:
                f.put(256+24,"HH3xB",1,1,28)
                f.ref(256+56,1024)
            else:
                f.put(256+80,"HH4xI",1,1,32)
                f.ref(256+112,1024)
            f.put(1024,"4B",5,15,25,255)
            with tempfile.TemporaryDirectory(dir=self.root) as tmp:
                table = Dictionaries(Path(tmp))
                table.collect(Resource(f.resource(5 if enhanced else 13),(13,5)),0,"1.ytd")
                self.assertEqual(table.files, {"../outside":"0.dds"})
                with Image.open(Path(tmp)/"0.dds") as image:
                    self.assertEqual(image.getpixel((0,0)),(5,15,25,255))
                self.assertFalse((self.root/"outside").exists())

    def test_invalid_span_size_and_index(self):
        for blob in (triangle(False)[:-5],triangle(True,True),triangle(False,True),
                     Record().resource(171),Record().resource(163)):
            dest = self.root/"invalid.glb"
            with self.assertRaises(ValueError):
                convert({"demo.yft":blob},"demo.yft",dest)
            self.assertFalse(dest.exists())

    def test_pinned_local_recovery(self):
        payload = b"checked input"
        digest = hashlib.sha256(payload).hexdigest()
        path = self.root/"Offline"
        path.mkdir()
        (path/"demo-1-py3-none-any.whl").write_bytes(payload)
        with patch.object(bootstrap,"CACHE",self.root/"cache"), patch.object(bootstrap,"ROOT",self.root), \
             patch.object(bootstrap,"urlopen") as network:
            cached = bootstrap.wheel("demo","1",digest)
            self.assertNotEqual(cached.parent,path)
            self.assertEqual(cached.read_bytes(),payload)
            network.assert_not_called()
        with patch.object(player,"OFFLINE",path),patch.object(player,"PIN",digest), \
             patch.object(player,"SIZE",len(payload)),patch.dict(os.environ,LOCALAPPDATA=str(self.root)), \
             patch("urllib.request.urlopen") as network:
            (path/player.ASSET).write_bytes(payload)
            self.assertEqual(player.fetch(lambda _:None,lambda:False).read_bytes(),payload)
            network.assert_not_called()

    @patch("vehicle_runtime.platform_support.IS_WINDOWS", True)
    def test_only_reviewed_matching_compiler_may_run(self):
        file = self.root/"test.exe"
        with patch.dict(os.environ, LOCALAPPDATA=str(self.root)), \
             patch("vehicle_runtime.helper_status.capabilities",return_value={}) as probe, \
             patch.object(compiler,"LOCAL_BUILDS",{compiler.build_id():hashlib.sha256(b"ok").hexdigest()}):
            file.write_bytes(b"unknown")
            with self.assertRaisesRegex(ValueError,"match"):
                compiler.reuse_encoder(file)
            probe.assert_not_called()
            file.write_bytes(b"ok")
            self.assertEqual(compiler.reuse_encoder(file),compiler.encoder_path())
            self.assertTrue(compiler.encoder_ready())
            with patch.object(compiler,"build_id",return_value="new"):
                self.assertFalse(compiler.encoder_ready())
                with self.assertRaises(ValueError):
                    compiler.reuse_encoder(file)
