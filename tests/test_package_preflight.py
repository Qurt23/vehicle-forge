import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_package_status import fixture
import project
import build_worker
from vehicle_runtime import library, package_preflight as pre


class PackagePreflight(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        (self.base/"Installed").mkdir()
        (self.base/"index.json").write_text("staged")
        self.source = self.base/"incoming"
        self.row = fixture(self.source)
        check = patch("native_preflight.check_package")
        self.native = check.start()
        self.addCleanup(check.stop)

    def state(self):
        return {p.relative_to(self.base):p.read_bytes() if p.is_file() else None
                for p in self.base.rglob("*")}

    def report(self, stock=(), profile=None):
        state = self.state()
        report = pre.inspect_package(self.source,self.base,"example",stock,profile)
        self.assertEqual(state,self.state())
        return report

    def test_first_install_on_fresh_runner_creates_library_only_after_approval(self):
        for key, existing_empty_index in (("a"*24, False), ("b"*24, True)):
            with self.subTest(existing_empty_index=existing_empty_index):
                base = self.base/"VehicleForge/Runners"/key/"VehicleForge"
                base.mkdir(parents=True)
                if existing_empty_index:
                    project.save(base/"catalog.json", [])
                    (base/"addons.tsv").write_text("", encoding="utf-8")
                state = self.state()
                report = pre.inspect_package(self.source,base,"example",())
                self.assertEqual(state,self.state())
                self.assertFalse(report["errors"])
                self.assertEqual(report["operation"],"Install")
                self.assertFalse((base/"Installed").exists())
                library.publish("example",self.source,base,reviewed=report["revisions"])
                self.assertEqual(list(library.discover(base)),[self.row])
                self.assertTrue((base/"Installed/example/package.json").is_file())

    def test_missing_previous_library_cannot_be_treated_as_fresh(self):
        (self.base/"Installed").rmdir()  # Only the empty synthetic test directory.
        project.save(self.base/"catalog.json", [{"model":"example"}])
        with self.assertRaisesRegex(ValueError,"Installed library is missing"):
            pre.inspect_package(self.source,self.base,"example",())
        with self.assertRaisesRegex(ValueError,"Installed library is missing"):
            library.publish("example",self.source,self.base)
        with self.assertRaisesRegex(ValueError,"Installed library is missing"):
            list(library.discover(self.base))
        self.assertFalse((self.base/"Installed").exists())

    def test_update_and_changed_library(self):
        report = self.report()
        self.assertFalse(report["errors"])
        library.publish("example",self.source,self.base,reviewed=report["revisions"])
        with self.assertRaisesRegex(ValueError,"changed during review"):
            library.publish("example",self.source,self.base,reviewed=report["revisions"])
        second = self.report()
        self.assertEqual(second["operation"],"Update")
        self.assertFalse(second["errors"])
        self.assertIn("Confirm replacement"," ".join(second["notes"]))

    def test_capacity_is_measured_for_replacement_without_copying_meshes(self):
        from vehicle_runtime import startup
        from metadata_control import hash32
        from startup_component import StartupCapacityError
        installed = self.base/"Installed"
        (self.base/"multi-host.json").write_text("{}")
        fixture(installed/"example")
        fixture(installed/"another", "another")
        catalog = self.base/"catalog"
        catalog.write_bytes(b"fixture")
        # Old and incoming files differ. Only the replacement can be linked.
        for folder, model in ((self.source, "example"), (installed/"another", "another")):
            stem = model + "_vehicleinfostr"
            data = folder/(stem + ".zmt")
            data.write_bytes(b"RSC8\x03" + bytes(11))
            meta = project.load(folder/"package.json")
            meta["infoKey"] = f"{hash32(stem):08x}"
            meta["files"][data.name] = project.digest(data)
            project.save(folder/"package.json", meta)
        self.enterContext(patch.object(startup, "environment", return_value={"catalog":catalog}))
        self.enterContext(patch.object(startup, "original", return_value=(b"stock", b"packed")))
        self.enterContext(patch.object(startup, "stock_ids", return_value=[str(i) for i in range(327)]))
        self.enterContext(patch.object(startup, "link_donor_info", return_value=b"linked"))
        def allocate(stock, first, *, _packages, space, **kwargs):
            self.assertEqual(first, "another")
            self.assertEqual([r[0] for r in _packages], ["another", "example"])
            space.update(main=321, tail=16)
            return b"fixture"
        with patch.object(startup, "extend", side_effect=allocate) as extend:
            report = self.report()
            self.assertEqual(report["errors"], [])
            self.assertIn("321 bytes", " ".join(report["notes"]))
            extend.assert_called_once()
        with patch.object(startup, "extend", side_effect=StartupCapacityError("pool overflow")):
            self.assertIn("2 add-ons exceed", " ".join(self.report()["errors"]))
            before = self.state()
            with patch.object(library.shutil, "copyfile") as copy:
                for review in (None, report["revisions"]):
                    with self.assertRaisesRegex(StartupCapacityError, "Remove an add-on"):
                        library.publish("example", self.source, self.base, reviewed=review)
                copy.assert_not_called()
            self.assertEqual(before, self.state())
            # Removing a package must stay possible even above the limit.
            library.publish("example", base=self.base)
            self.assertFalse((installed/"example").exists())
            self.assertTrue((installed/"another").exists())

    def test_deviant_review_checks_dependencies_before_install(self):
        from test_donor_profiles import candidate
        model = self.row["modelId"]
        row = self.row | candidate() | dict(modelId=model,modelHash=self.row["modelHash"])
        resource = self.source/(model+"_handlinginfo.zmt")
        resource.write_bytes(b"private handling fixture")
        row["files"][resource.name] = project.digest(resource)
        project.save(self.source/"package.json",row)
        with patch("reference_data.environment",return_value={"archive":"fixture"}), patch(
                "donor_profiles.check_inputs") as check_inputs:
            report = self.report()
            self.assertFalse(report["errors"])
            check_inputs.assert_called_once_with("deviant","fixture")
            check_inputs.side_effect = ValueError("Missing Deviant archive")
            self.assertIn("Missing Deviant archive"," ".join(self.report()["errors"]))
            check_inputs.side_effect = None
            library.publish(model,self.source,self.base,reviewed=report["revisions"])
            self.assertEqual(next(library.discover(self.base))["donor"],"deviant")

    def test_aggregate(self):
        fixture(self.base/"Installed"/"other")
        self.row.update(version=7,build="unknown",componentCatalog={})
        project.save(self.source/"package.json",self.row)
        (self.source/"example_hi.zft").unlink()
        info = dict(game="unknown",abi=0,packages=[],missing=["menu"],error="Unverified")
        errors = " ".join(self.report([self.row["modelHash"]],info)["errors"])
        for text in ("Duplicate model ID","identity conflict","hash conflict","package version",
                     "title build","component catalog","example_hi.zft","menu","ABI"):
            self.assertIn(text,errors)

    def test_resource_collision(self):
        fixture(self.base/"Installed"/"example_hi","example_hi")
        self.assertIn("hash conflict"," ".join(self.report()["errors"]))

    def test_approved_worker_transaction(self):
        report = self.report()
        with patch.object(pre,"review",return_value=report), patch.object(
                build_worker.runners,"directory",return_value=self.base), patch(
                "sys.stdin",io.StringIO("install\n")), patch("build_events.stage"):
            build_worker.review_install(self.base,build_worker.runners.REFERENCE,self.source,"example")
        self.assertEqual(list(library.discover(self.base)),[self.row])
        self.assertEqual((self.base/"index.json").read_text(),"staged")

    def test_declined_or_blocked(self):
        report = self.report()
        with patch.object(pre,"review",return_value=report), patch.object(library,"publish") as publish:
            with patch("sys.stdin",io.StringIO("cancel\n")):
                build_worker.review_install(self.base,"key",self.source,"example")
            report["errors"].append("blocked")
            with patch("sys.stdin",io.StringIO("install\n")), self.assertRaises(ValueError):
                build_worker.review_install(self.base,"key",self.source,"example")
            publish.assert_not_called()
            self.assertFalse((self.base/"commit").exists())
