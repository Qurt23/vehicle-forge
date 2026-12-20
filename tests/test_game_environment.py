import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import os

from vehicle_runtime import game_environment as env, runners, library
from project import digest, save
import workspace_paths


class GameEnvironmentTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.home=self.root/"app"
        self.home.mkdir()
        self.source=self.root/"game"
        self.source.mkdir()
        self.key="a"*24
        self.profile=self.home/"Runners"/self.key/"VehicleForge"
        self.profile.mkdir(parents=True)
        for name in ("game_scarlett_master.exe","packs.rpf","levels.rpf","data.bin"):
            (self.source/name).write_bytes(name.encode())
        self.before={p.name:digest(p) for p in self.source.iterdir()}
        self.dest=self.home/"GameEnvironments"/self.key
        for stub in (patch.object(runners,"HOME",self.home),patch.object(library,"HOME",self.home),
                     patch.object(runners,"TITLE",self.before["game_scarlett_master.exe"]),
                     patch.object(runners,"environment",return_value={"archive":str(self.source/"packs.rpf")}),
                     patch.object(runners,"inspect",return_value=dict(abi=1,pairing_status="verified",dependency_status="available")),
                     patch.object(env,"ensure_idle"),patch.object(env,"original"),
                     patch.object(runners,"configure",side_effect=lambda key,title:save(self.profile/"multi-host.json",{"title":str(title)}))):
            stub.start()
            self.addCleanup(stub.stop)

    def test_copy_and_reuse(self):
        _,_,size=env.plan(self.home,self.key)
        self.assertEqual(size,sum(p.stat().st_size for p in self.source.iterdir()))
        env.prepare(self.home,self.key)
        self.assertEqual(self.before,{p.name:digest(p) for p in self.dest.iterdir()})
        self.assertEqual(self.before,{p.name:digest(p) for p in self.source.iterdir()})
        self.assertTrue(all(p.stat().st_nlink==1 for p in self.dest.iterdir()))
        with patch.object(runners,"require"),patch.object(env,"copy_verified",side_effect=AssertionError):
            env.prepare(self.home,self.key)

    def test_interruption_storage_and_retry(self):
        for fault in (patch.object(env,"copy_verified",side_effect=OSError("interrupted")),
                      patch.object(env,"check_folder",side_effect=ValueError("insufficient space")),
                      patch.object(env,"ensure_idle",side_effect=ValueError("running"))):
            with fault, self.assertRaises((ValueError,OSError)):
                env.prepare(self.home,self.key)
            self.assertFalse(self.dest.exists())
            self.assertFalse((self.profile/"multi-host.json").exists())
            self.assertFalse(list(self.dest.parent.glob(".prepare-*")))
        env.prepare(self.home,self.key)
        self.assertTrue(self.dest.is_dir())

    def test_recover_copy_after_binding_failure(self):
        with patch.object(runners,"configure",side_effect=ValueError("binding failed")):
            with self.assertRaises(ValueError):
                env.prepare(self.home,self.key)
        with patch.object(env,"copy_verified",side_effect=AssertionError):
            env.prepare(self.home,self.key)
        self.assertTrue((self.profile/"multi-host.json").exists())

    def test_reject_hardlinked_destination(self):
        self.dest.mkdir(parents=True)
        for path in self.source.iterdir():
            os.link(path,self.dest/path.name)
        with self.assertRaisesRegex(ValueError,"differs"):
            env.prepare(self.home,self.key)
        self.assertFalse((self.profile/"multi-host.json").exists())
