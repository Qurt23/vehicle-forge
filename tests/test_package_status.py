from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import project
from vehicle_runtime import library, package_status as status


def fixture(root, model="example"):
    root.mkdir()
    files = {}
    for suffix in (".zft","_mid.zft","_hi.zft","_vehicleinfostr.zmt"):
        path = root/(model+suffix)
        path.write_bytes(b"synthetic")
        files[path.name] = project.digest(path)
    (root/"startup.body").write_bytes(b"fixture")
    row = dict(modelId=model,modelHash=project.model_hash(model),version=1,build="1.0.2.1",
               donor="phoenix",componentCatalog=dict(binding="startup",profile="phoenix",variants=1),files=files,
               startupBody=project.digest(root/"startup.body"),
               identity=dict(manufacturer="Example",name="A",version="1.0.0"))
    project.save(root/"package.json",row)
    return row


class SessionStatus(unittest.TestCase):
    def test_new_profile_without_vehicles_is_distinct_from_damaged_startup(self):
        from metadata_append import BASE_SHA
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            path = root/"multi-host.json"
            cfg = dict(root=work, provider="data/vise_addons", lastBody=BASE_SHA)
            project.save(path,cfg)
            self.assertIn("Compile & Install",status.snapshot(root,[])[1])
            project.save(path,dict(cfg,lastBody="changed"))
            self.assertIn("invalid",status.snapshot(root,[])[1])
            project.save(path,cfg)
            (root/cfg["provider"]).mkdir(parents=True)
            self.assertIn("invalid",status.snapshot(root,[])[1])

    def test_legacy_layered_profile_never_recommends_play_or_restart(self):
        from metadata_append import BASE_SHA
        from vehicle_runtime.stock_player import LEGACY_LAYERED_SCOPE
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            project.save(root/"multi-host.json", dict(
                root=work, provider="data/vise_addons", lastBody=BASE_SHA, transport=LEGACY_LAYERED_SCOPE))

            def check(rows, expected):
                states, note = status.snapshot(root, rows)
                self.assertIn("0.9.10", note)
                self.assertIn("Play blocked", note)
                self.assertIn("0.9.7", note)
                self.assertNotRegex(note.lower(), "launch|restart")
                self.assertIn(expected, note)
                return states

            self.assertEqual(check([], "Compile & Install"), {})
            provider = root/"data/vise_addons"
            provider.mkdir(parents=True)
            row = {"modelId": "example"}
            index = dict(body=BASE_SHA, models=["example"], revisions={"example": status.revision(row)})
            project.save(provider/"index.json", index)
            self.assertEqual(check([row], "Startup staged")["example"], "Installed / Staged")
            updated = dict(row, version=2)
            self.assertIn("Pending update", check([updated], "Rebuild startup")["example"])
            with patch.object(status, "process_stamp", return_value=42):
                status.record_launch(root, 123, index)
                self.assertIn("Active session", check([row], "Play blocked")["example"])
                project.save(provider/"index.json", dict(index, body="stale"))
                self.assertIn("Pending install", check([row], "missing or invalid")["example"])

    def test_classic_profile_keeps_launch_and_recovery_hints(self):
        from metadata_append import BASE_SHA
        from vehicle_runtime.stock_player import SCOPE
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            self.assertIn("Local library only", status.snapshot(root, [])[1])
            project.save(root/"multi-host.json", dict(
                root=work, provider="data/vise_addons", lastBody=BASE_SHA, transport=SCOPE))
            self.assertIn("prepare your first launch", status.snapshot(root, [])[1])
            provider = root/"data/vise_addons"
            provider.mkdir(parents=True)
            self.assertIn("missing or invalid", status.snapshot(root, [])[1])
            project.save(provider/"index.json", dict(body=BASE_SHA, models=[]))
            self.assertIn("Launch to use staged packages", status.snapshot(root, [])[1])

    def test_running_process_has_stable_creation_stamp(self):
        import os
        stamp = status.process_stamp(os.getpid())
        self.assertTrue(stamp)
        self.assertEqual(stamp,status.process_stamp(os.getpid()))

    @patch("native_preflight.check_package")
    @patch("vehicle_runtime.startup.check_capacity")
    def test_transactions_and_same_version_update(self, capacity, native):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            (base/"Installed").mkdir()
            source = base/"source"
            row = fixture(source)
            provider = base/"data/vise_addons"
            provider.mkdir(parents=True)
            project.save(base/"multi-host.json",dict(root=folder,provider="data/vise_addons",lastBody="abc"))

            def state():
                return status.snapshot(base,list(library.discover(base)))[0].get("example","")

            library.publish("example",source,base)
            self.assertIn("Pending install",state())
            index = dict(models=["example"], body="abc")
            project.save(provider/"index.json",index)
            self.assertIn("Rebuild to verify",state())
            index["revisions"] = {"example":status.revision(row)}
            project.save(provider/"index.json",index)
            self.assertEqual(state(),"Installed / Staged")
            with patch.object(status,"process_stamp",return_value=42):
                status.record_launch(base,123,index)
                self.assertIn("Active session",state())
            with patch.object(status,"process_stamp",return_value=43):
                self.assertNotIn("Active session",state())
            row["identity"]["name"]="B"
            project.save(source/"package.json",row)
            library.publish("example",source,base)
            self.assertIn("Pending update",state())
            with patch.object(library,"refresh",side_effect=OSError("locked")):
                with self.assertRaises(OSError):
                    library.publish("example",base=base)
            self.assertIn("Pending update",state())
            library.publish("example",base=base)
            self.assertIn("Pending removal",state())
            self.assertEqual(capacity.call_count, 2)
