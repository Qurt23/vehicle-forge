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
        self.dest=self.home/"GameEnvironments"/(self.key+"-shared")
        for stub in (patch("vehicle_runtime.platform_support.IS_WINDOWS", True),
                     patch.object(runners,"HOME",self.home),patch.object(library,"HOME",self.home),
                     patch.object(runners,"TITLE",self.before["game_scarlett_master.exe"]),
                     patch.object(runners,"environment",return_value={"archive":str(self.source/"packs.rpf")}),
                     patch.object(runners,"inspect",return_value=dict(abi=1,pairing_status="verified",dependency_status="available")),
                     patch.object(env,"ensure_idle"),patch.object(env,"original"),
                     patch.object(runners,"configure",side_effect=lambda key,title,**kwargs:save(self.profile/"multi-host.json",{"title":str(title)}))):
            stub.start()
            self.addCleanup(stub.stop)


    def interrupted(self):
        from vehicle_runtime import archive_stage
        runners.inspect.return_value.update(abi=0,original_vfs=True)
        folder = archive_stage.folder(self.dest)
        folder.mkdir(parents=True)
        src = self.source/"packs.rpf"
        dst = folder/"packs.rpf"
        def interrupt(stream, out, length):
            out.write(stream.read(4))
            raise InterruptedError
        with patch.object(archive_stage.shutil, "copyfileobj", interrupt), self.assertRaises(InterruptedError):
            archive_stage.copy_verified(src, dst)
        return src, dst

    def test_recover_private_archive_after_process_interruption(self):
        src, dst = self.interrupted()
        inode = dst.stat().st_ino
        self.assertEqual(env.plan(self.home,self.key)[2],src.stat().st_size-4)
        self.prepare_stock()
        self.assertEqual((self.dest/"packs.rpf").stat().st_ino, inode)
        self.assertEqual(digest(src), digest(self.dest/"packs.rpf"))
        self.assertFalse(list(self.dest.parent.glob(".prepare-*")))

    def test_resume_rejects_modified_prefix_and_unknown_contents(self):
        src, dst = self.interrupted()
        dst.write_bytes(b"oops")
        with self.assertRaisesRegex(ValueError, "differs"):
            env.prepare(self.home, self.key)
        self.assertEqual(dst.read_bytes(), b"oops")
        (dst.parent/"personal.txt").write_bytes(b"keep")
        with self.assertRaisesRegex(ValueError, "changed preparation"):
            env.prepare(self.home, self.key)
        self.assertEqual((dst.parent/"personal.txt").read_bytes(), b"keep")
        self.assertEqual(digest(src), self.before["packs.rpf"])

    def prepare_stock(self):
        runners.inspect.return_value.update(abi=0, original_vfs=True)
        env.prepare(self.home, self.key)
        self.assertEqual(list(self.dest.iterdir()), [self.dest/"packs.rpf"])
        self.assertEqual(runners.configure.call_args.kwargs["session_view"], self.dest)
        self.assertFalse((self.dest/"packs.rpf").samefile(self.source/"packs.rpf"))

    @unittest.skipUnless(os.name == "nt", "Windows protected title links")
    def test_original_profile_links_have_no_unguarded_lifetime(self):
        from vehicle_runtime.shared_game import shared_file_handles
        (self.source/"data").mkdir()
        personal = self.source/"data/settings.ini"
        personal.write_bytes(b"untouched")
        untouched = personal.stat().st_file_attributes
        self.prepare_stock()
        paths = env.validate_session(self.source, self.dest)
        with shared_file_handles(paths):
            with env.session_links(self.source, self.dest):
                self.assertTrue(personal.samefile(self.dest/"data/settings.ini"))
                with self.assertRaises(OSError):
                    with (self.dest/"data/settings.ini").open("r+b"):
                        self.fail("Shared file opened for writing")
                with (self.dest/"packs.rpf").open("r+b") as output:
                    output.write(b"X")
            self.assertEqual(list(self.dest.iterdir()), [self.dest/"packs.rpf"])
        self.assertEqual(personal.read_bytes(), b"untouched")
        self.assertEqual(personal.stat().st_file_attributes, untouched)
        self.assertEqual(digest(self.source/"packs.rpf"), self.before["packs.rpf"])

    def test_original_profile_interrupt_and_refuse_foreign_files(self):
        self.prepare_stock()
        link = os.link
        def fail(src, dest):
            if dest.name == "levels.rpf":
                raise OSError("interrupted")
            link(src, dest)
        with patch.object(env.os, "link", side_effect=fail), self.assertRaisesRegex(OSError, "interrupted"):
            with env.session_links(self.source, self.dest):
                self.fail("Should not launch")
        self.assertEqual(list(self.dest.iterdir()), [self.dest/"packs.rpf"])
        foreign = self.dest/"data.bin"
        foreign.write_bytes(b"mine")
        with self.assertRaisesRegex(ValueError, "changed"):
            env.validate_session(self.source, self.dest)
        self.assertEqual(foreign.read_bytes(), b"mine")
        self.assertEqual(self.before, {p.name:digest(p) for p in self.source.iterdir()})

    @unittest.skipUnless(os.name == "nt", "Windows game supervisor")
    def test_original_profile_supervisor_removes_links_after_child_exit(self):
        import subprocess
        import sys
        from vehicle_runtime.shared_game import launch_shared
        from vehicle_runtime.stock_player import SCOPE
        self.prepare_stock()
        (self.home/"logs").mkdir()
        marker = self.home/"protected"
        cfg = dict(transport=SCOPE, arguments=["run", str(self.dest/"game_scarlett_master.exe")])
        script = ("from pathlib import Path\n"
                  f"p=Path({str(self.dest/'levels.rpf')!r})\n"
                  "assert p.is_file()\n"
                  "try: p.open('r+b').close()\n"
                  f"except PermissionError: Path({str(marker)!r}).touch()\n")
        with (self.home/"logs/guard.log").open("wb") as stream:
            child = launch_shared(cfg, self.source, [sys.executable, "-c", script],
                                  cwd=self.home, env=os.environ.copy(), creationflags=subprocess.CREATE_NO_WINDOW,
                                  stdout=stream, stderr=subprocess.STDOUT)
        self.assertEqual(child.supervisor.wait(timeout=12), 0)
        self.assertTrue(marker.exists(), (self.home/"logs/guard.log").read_text(errors="replace"))
        self.assertEqual(list(self.dest.iterdir()), [self.dest/"packs.rpf"])
        self.assertEqual(self.before, {p.name:digest(p) for p in self.source.iterdir()})

    def test_partial_archive_copy_is_removed_without_touching_originals(self):
        def partial(src, dst):
            dst.write_bytes(b"partial")
            raise OSError("no space")
        with patch.object(env, "copy_verified", side_effect=partial), self.assertRaisesRegex(OSError, "no space"):
            env.prepare(self.home,self.key)
        self.assertFalse(self.dest.exists())
        self.assertFalse(list(self.dest.parent.glob(".prepare-*")))
        self.assertEqual(self.before, {p.name:digest(p) for p in self.source.iterdir()})

    def test_copy_and_reuse(self):
        _,_,size=env.plan(self.home,self.key)
        self.assertEqual(size,(self.source/"packs.rpf").stat().st_size)
        env.prepare(self.home,self.key)
        self.assertEqual(self.before,{p.name:digest(p) for p in self.dest.iterdir()})
        self.assertEqual(self.before,{p.name:digest(p) for p in self.source.iterdir()})
        self.assertEqual((self.dest/"packs.rpf").stat().st_nlink,1)
        for file in self.dest.iterdir():
            if file.name!="packs.rpf":
                self.assertTrue(file.samefile(self.source/file.name))

    def test_overlay_copies_only_archive_without_hardlinks(self):
        info=dict(abi=1,pairing_status="verified",dependency_status="available",startup_archive_overlay=True)
        destination=self.home/"GameEnvironments"/(self.key+"-overlay")
        with patch.object(runners,"inspect",return_value=info), \
                patch.object(env.os,"link",side_effect=AssertionError("no hardlinks")), \
                patch("vehicle_runtime.filesystem.require_shared_game_volume",side_effect=AssertionError("not needed")):
            _,actual,size=env.plan(self.home,self.key)
            self.assertEqual(actual,destination)
            self.assertEqual(size,(self.source/"packs.rpf").stat().st_size)
            env.prepare(self.home,self.key)
        self.assertEqual([p.name for p in destination.iterdir()],["packs.rpf"])
        self.assertEqual(set(env.validate_overlay(self.source,destination)),set(self.source.iterdir()))
        self.assertEqual(self.before,{p.name:digest(p) for p in self.source.iterdir()})
        self.assertFalse((destination/"packs.rpf").samefile(self.source/"packs.rpf"))
        self.assertEqual(runners.configure.call_args.kwargs["overlay_archive"],destination/"packs.rpf")
        with patch.object(runners,"require"),patch.object(env,"copy_verified",side_effect=AssertionError):
            env.prepare(self.home,self.key)

    @unittest.skipUnless(os.name == "nt", "Windows shared-file guard")
    def test_shared_files_guard_survives_parent_handle_close(self):
        import subprocess
        import sys
        from vehicle_runtime.shared_game import shared_file_handles
        env.prepare(self.home,self.key)
        source=self.source/"levels.rpf"
        view=self.dest/source.name
        with shared_file_handles([source]) as startup:
            child=subprocess.Popen([sys.executable,"-c","import time;time.sleep(3)"],
                                    startupinfo=startup,close_fds=True)
        try:
            with self.assertRaises(OSError):
                with view.open("r+b"): pass
            with self.assertRaises(OSError):
                with source.open("r+b"): pass
            with (self.dest/"packs.rpf").open("r+b"): pass
        finally:
            child.terminate()
            child.wait()
        with source.open("r+b"): pass

    @unittest.skipUnless(os.name == "nt", "Windows shared-file guard")
    def test_guard_keeps_locks_across_runner_child_process(self):
        import subprocess
        import sys
        import time
        from vehicle_runtime.shared_game import launch_shared
        env.prepare(self.home,self.key)
        (self.home/"logs").mkdir()
        done=self.home/"done"
        started=self.home/"started"
        child_code=("import time;from pathlib import Path;"
                    f"Path({str(started)!r}).touch();time.sleep(1.5);"
                    f"Path({str(done)!r}).touch()")
        parent_code=("import subprocess,sys;"
                     f"subprocess.Popen([sys.executable,'-c',{child_code!r}])")
        config=dict(arguments=["run",str(self.dest/"game_scarlett_master.exe")])
        with (self.home/"logs/guard.log").open("wb") as stream:
            launched=launch_shared(config,self.source,[sys.executable,"-c",parent_code],
                          cwd=self.home,env=os.environ.copy(),creationflags=subprocess.CREATE_NO_WINDOW,
                          stdout=stream,stderr=subprocess.STDOUT)
        for _ in range(50):
            if started.exists():break
            time.sleep(.05)
        self.assertTrue(started.exists())
        with self.assertRaises(OSError):
            with (self.dest/"levels.rpf").open("r+b"):pass
        for _ in range(100):
            if done.exists():break
            time.sleep(.05)
        self.assertTrue(done.exists())
        launched.supervisor.wait(timeout=10)
        for _ in range(50):
            try:
                with (self.dest/"levels.rpf").open("r+b"):pass
                break
            except OSError:
                time.sleep(.05)
        else:
            self.fail("Guard did not release locks after descendants exited")

    def test_guard_publishes_to_an_initially_absent_status_file(self):
        import json
        from unittest.mock import Mock
        from vehicle_runtime.shared_game import launch_shared
        env.prepare(self.home,self.key)
        (self.home/"logs").mkdir()
        config=dict(arguments=["run",str(self.dest/"game_scarlett_master.exe")])
        guard=Mock()
        def launch(command, **kwargs):
            status=Path(json.loads(command[-1])[3])
            self.assertTrue(status.parent.is_dir())
            self.assertFalse(status.exists())
            save(status,{"pid":123})
            return guard
        with patch("vehicle_runtime.shared_game.subprocess.Popen",side_effect=launch):
            result=launch_shared(config,self.source,["fixture"],cwd=self.home)
        self.assertEqual(result.pid,123)
        self.assertIs(result.supervisor,guard)
        self.assertFalse(list((self.home/"logs").iterdir()))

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

    def test_switch_preserves_previous_binding_on_failure(self):
        existing=self.profile/"multi-host.json"
        save(existing,{"arguments":["run","old-title.exe"]})
        before=existing.read_bytes()
        with patch.object(runners,"configure",side_effect=ValueError("binding failed")):
            with self.assertRaisesRegex(ValueError,"binding failed"):
                env.prepare(self.home,self.key,replace=True)
        self.assertEqual(existing.read_bytes(),before)
        env.prepare(self.home,self.key,replace=True)
        self.assertNotEqual(existing.read_bytes(),before)
        self.assertEqual(next(self.profile.glob("multi-host.before-shared-*.json")).read_bytes(),before)

    def test_unbound_empty_session_requires_full_space_and_private_copy(self):
        runners.inspect.return_value.update(abi=0,original_vfs=True)
        self.dest.mkdir(parents=True)
        _,target,needed=env.plan(self.home,self.key)
        self.assertEqual(target,self.dest)
        self.assertEqual(needed,(self.source/"packs.rpf").stat().st_size)
        self.prepare_stock()
        self.assertEqual(digest(self.dest/"packs.rpf"),self.before["packs.rpf"])
        self.assertFalse(list(self.dest.parent.glob(".prepare-*")))

    def test_empty_session_rechecks_ownership_after_copy(self):
        runners.inspect.return_value.update(abi=0,original_vfs=True)
        self.dest.mkdir(parents=True)
        original_copy=env.copy_verified
        other=self.dest/"packs.rpf"
        def added_during_copy(src,dst):
            original_copy(src,dst)
            other.write_bytes(b"added by another process")
        with patch.object(env,"copy_verified",side_effect=added_during_copy):
            with self.assertRaisesRegex(ValueError,"changed during preparation"):
                env.prepare(self.home,self.key)
        self.assertEqual(other.read_bytes(),b"added by another process")
        self.assertFalse((self.profile/"multi-host.json").exists())
        self.assertFalse(list(self.dest.parent.glob(".prepare-*")))
        self.assertEqual(digest(self.source/"packs.rpf"),self.before["packs.rpf"])

    def test_unbound_directory_with_unrelated_contents_is_not_repaired(self):
        runners.inspect.return_value.update(abi=0,original_vfs=True)
        self.dest.mkdir(parents=True)
        keep=self.dest/"notes.txt"
        keep.write_bytes(b"keep")
        with patch.object(env,"copy_verified",side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError,"incomplete"):
                env.prepare(self.home,self.key)
        self.assertEqual(keep.read_bytes(),b"keep")
        self.assertFalse((self.dest/"packs.rpf").exists())
        self.assertFalse((self.profile/"multi-host.json").exists())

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
        with self.assertRaisesRegex(ValueError,"separate writable test copy"):
            env.prepare(self.home,self.key)
        self.assertFalse((self.profile/"multi-host.json").exists())
