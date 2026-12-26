"""Storage regressions use only disposable files and the normal validation paths."""
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zlib

import build_storage
import game_resources
import project
import storage_review
import workspace_storage
from test_package_status import fixture
from vehicle_runtime import library, package_storage, package_status, source_player, studio_history


class StorageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.home = self.root/"VehicleForge"
        self.home.mkdir()
        self.enterContext(patch.object(project, "HOME", self.home))
        self.enterContext(patch.object(library, "HOME", self.home))
        self.enterContext(patch.object(game_resources, "home", return_value=self.home))

    def test_build_reuses_verified_output_and_repairs_without_overwriting_damage(self):
        def generate(p, paths, target, scratch):
            scratch.mkdir()
            (scratch/"raw.zft").write_bytes(b"temporary")
            fixture(target/"native")
        p = dict(model="example", config={"wheel_source":"imported"})
        with patch.object(build_storage, "inputs", return_value=("1"*64, {}, 0)), \
             patch("native_preflight.check_package") as check:
            first = build_storage.compile_once(p, {}, generate)
            self.assertEqual(list(first.parent.parent.iterdir()), [first.parent])
            again = build_storage.compile_once(p, {}, self.fail)
            self.assertEqual(again, first)
            check.assert_called_once_with(first, "example", wheel_source="imported")
            (first/"example.zft").write_bytes(b"corrupt")
            second = build_storage.compile_once(p, {}, generate)
            self.assertNotEqual(first, second)
            self.assertEqual((first/"example.zft").read_bytes(), b"corrupt")
            self.assertEqual(second, build_storage.compile_once(p, {}, self.fail))

    def test_build_key_covers_source_textures_options_donor_archive_and_compiler(self):
        inputs = self.root/"data"
        inputs.mkdir()
        paths = {name: inputs/name for name in ("source","texture","archive","encoder","index","donor")}
        for path in paths.values():
            path.write_bytes(b"one")
        project.save(paths["index"], {"source":"path", "records":[1]})
        compiler = self.root/"compiler"
        compiler.mkdir()
        paths["code"] = compiler/"make.py"
        paths["code"].write_bytes(b"one")
        with patch.object(project, "ROOT", self.root), \
             patch.object(project, "assets", return_value=[paths["source"], paths["texture"]]), \
             patch("tools.setup_sources.encoder_path", return_value=paths["encoder"]), \
             patch("reference_data.settings", return_value=paths["index"]):
            def key(wheels="imported"):
                return build_storage.inputs(dict(source=str(paths["source"]), wheels=wheels),
                        dict(archive=paths["archive"], catalog=paths["donor"]))[0]
            before = key()
            self.assertNotEqual(before, key("donor"))
            for name in ("source", "texture", "archive", "encoder", "donor", "code"):
                with self.subTest(name=name):
                    paths[name].write_bytes(b"two")
                    self.assertNotEqual(before, key())
                    paths[name].write_bytes(b"one")
            self.assertEqual(before, key())

    def test_compile_error_and_enospc_leave_no_staging(self):
        def fail(p, paths, target, scratch):
            (target/"partial").write_bytes(b"partial")
            raise RuntimeError("interrupted")
        p = dict(model="example", config={})
        with patch.object(build_storage, "inputs", return_value=("2"*64, {}, 0)):
            with self.assertRaisesRegex(RuntimeError, "interrupted"):
                build_storage.compile_once(p, {}, fail)
            with patch("shutil.disk_usage") as space:
                space.return_value.free = 1024
                with self.assertRaisesRegex(ValueError, "available"):
                    build_storage.compile_once(p, {}, fail)
        self.assertFalse(list((self.home/"Builds").iterdir()))

    def test_successful_jobs_keep_one_log_but_not_partial_jobs(self):
        for text in ("first", "second"):
            job = Path(tempfile.mkdtemp(dir=self.home))
            project.save(job/"job.json", dict(action="compile"))
            (job/"build.log").write_text(text)
            current = build_storage.keep_latest_log(job, "compile")
            self.assertEqual(current.read_text(), text)
            self.assertFalse(job.exists())
        self.assertEqual(len(list(self.home.glob("*.log"))), 1)
        current.write_text("changed")
        job = Path(tempfile.mkdtemp(dir=self.home))
        project.save(job/"job.json", dict(action="compile"))
        (job/"build.log").write_text("extra")
        self.assertEqual(build_storage.keep_latest_log(job, "compile"), job/"build.log")
        self.assertEqual(current.read_text(), "changed")

    def test_migration_with_checked_history_and_workspace_downloads(self):
        for sub in ("Projects", "Builds", "Installed", "RunnerSources", "RunnerBuilds"):
            (self.home/sub).mkdir()
        (self.home/"RunnerSources/source.zip").write_bytes(b"pin")
        (self.home/"RunnerBuilds/manifest").write_bytes(b"component")
        row = fixture(self.home/"Installed/example")
        old = package_status.revision(row)
        studio_history.backup(self.home, "example", old)
        dest = self.root/"moved"
        workspace_storage.activate(self.home, dest, action="move")
        new = package_storage.installed(self.home)
        self.assertEqual(library.check_build(new/".history"/old), row)
        self.assertEqual((dest/"RunnerBuilds/manifest").read_bytes(), b"component")
        with patch.object(source_player, "home", return_value=self.home):
            self.assertEqual(source_player.inputs(), dest/"RunnerSources")
            self.assertEqual((source_player.inputs()/"source.zip").read_bytes(), b"pin")
            self.assertEqual(source_player.pointer("lmb-0.8.1").parent, self.home/"LocalRunnerBuilds")

    def test_identical_install_refreshes_the_catalog_without_copying(self):
        source = self.root/"native"
        fixture(source)
        with patch("native_preflight.check_package"):
            library.publish("example", source, base=self.home)
            index = self.home/"catalog.json"
            index.unlink()
            with patch("shutil.copyfile", side_effect=AssertionError):
                library.publish("example", source, base=self.home)
            self.assertEqual(project.load(index)[0]["model"], "example")

    def test_cache_review_preserves_shared_unknown_changed_and_session_files(self):
        folder = self.home/"Compression"
        folder.mkdir()
        payload = b"fixture"
        packed = zlib.compress(payload)
        path = folder/(hashlib.sha256(payload).hexdigest()+".deflate")
        other = folder/("b"*64+".deflate")
        path.write_bytes(packed)
        other.write_bytes(packed)
        session = self.home/"RunnerSessions"/"profile"/"cache"
        session.mkdir(parents=True)
        (session/path.name).write_bytes(packed)
        with patch("metadata_control.STORED", len(packed)):
            root, sizes, candidates = storage_review.inventory(self.home)
            self.assertEqual(sizes["removable"], len(packed))
            self.assertEqual(set(candidates), {path.name})
            path.write_bytes(b"changed")
            self.assertEqual(storage_review.clear(self.home, root, candidates), 0)
            path.write_bytes(packed)
            _, _, candidates = storage_review.inventory(self.home)
            link = self.root/"link"
            os.link(path, link)
            self.assertEqual(storage_review.clear(self.home, root, candidates), 0)
            link.unlink()
            _, _, candidates = storage_review.inventory(self.home)
            self.assertEqual(storage_review.clear(self.home, root, candidates), len(packed))
        self.assertFalse(path.exists())
        self.assertTrue(other.exists())
        self.assertTrue((session/path.name).is_file())

    def test_matching_archive_copies_are_counted_but_kept_private(self):
        for key in ("first", "second"):
            folder = self.home/"GameEnvironments"/key
            folder.mkdir(parents=True)
            (folder/"packs.rpf").write_bytes(b"same")
        _, sizes, candidates = storage_review.inventory(self.home, compare=True)
        self.assertEqual((sizes["runners"], sizes["duplicates"], candidates), (8, 1, {}))
