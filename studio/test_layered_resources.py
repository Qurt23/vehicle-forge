"""Fixtures for the official VISE XML patch contract. No original data."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

import game_resources
import reference_data
import resource_dialog
from local_game_resources import LocalGameResources
from vehicle_runtime import compatibility, layered_startup as layer


class FirstUse(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.home = self.root / "VehicleForge"
        self.game = self.root / "New [test] (Ä)"
        self.game.mkdir()
        self.title = self.game / "original.exe"
        self.title.write_bytes(b"fixture")
        self.common = self.game / "common.rpf"
        self.common.write_bytes(b"source")
        for name in ("levels", "packs", "data"):
            (self.game / (name + ".rpf")).write_bytes(b"test")
        self.enterContext(patch.dict(os.environ, LOCALAPPDATA=str(self.root),
                                     VEHICLE_FORGE_STOCK_PORT="5000"))
        self.enterContext(patch.object(compatibility, "TITLE", layer.digest(self.title)))
        self.enterContext(patch.object(layer, "COMMON", layer.digest(self.common)))
        self.enterContext(patch.object(layer, "COMMON_SIZE", self.common.stat().st_size))
        self.cat = bytes(458752)
        self.enterContext(patch("provider_inputs.PREFIX", hashlib.sha256(self.cat).hexdigest()))

    def test_first_use_without_export_or_provider(self):
        path = self.root / "catalog.psin"
        path.write_bytes(self.cat)
        with patch.object(LocalGameResources, "catalog", return_value=(path, "verified")), \
                patch.object(game_resources, "discover", side_effect=AssertionError), \
                patch.object(LocalGameResources, "changeset", side_effect=AssertionError), \
                patch("provider_inputs.fetch_stock_changeset", side_effect=AssertionError), \
                patch.object(resource_dialog, "prepare") as prepare:
            row, notes = resource_dialog.scan_resources(
                self.game, "First", title_hint=self.title, layered=True)
        self.assertEqual(row["catalog"], str(path))
        self.assertFalse(row.get("changeset"))
        self.assertFalse(any("missing original startup" in n.lower() for n in notes))
        self.assertEqual(prepare.call_args.args[2], "")
        self.assertEqual(game_resources.read(self.home)["active"], "First")

    def test_wrong_version_and_missing_input_leave_previous_profile(self):
        game_resources.save("Previous", {"title": str(self.title)})
        before = game_resources.read()
        for value in (b"CHANGE", b"size", None):
            if value is None:
                self.common.unlink()
            else:
                self.common.write_bytes(value)
            with self.assertRaises((ValueError, OSError)):
                resource_dialog.scan_resources(self.game, "New", layered=True)
            self.assertEqual(game_resources.read(), before)
        with self.assertRaisesRegex(ValueError, "original folder"):
            game_resources.layered_inputs(self.home, self.title, lambda _: None)

    def test_recheck_on_offline_launch_isolated_from_classic(self):
        store = self.home / "References" / "fixture"
        store.mkdir(parents=True)
        (store / "catalog.pso").write_bytes(self.cat)
        index = dict(build=game_resources.BUILD, schema=1, title=str(self.title),
                     source=str(store), sourceInputs=LocalGameResources(self.title).snapshot())
        reference_data.settings(self.home).write_text(json.dumps(index), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "ccs_core_vehicle"):
            reference_data.environment(self.home)
        self.assertIsNone(reference_data.environment(self.home, layered=True)["changeset"])
        self.common.write_bytes(b"CHANGE")
        with self.assertRaises(ValueError):
            reference_data.environment(self.home, layered=True)

    def test_patch_only_declares_owned_fragments(self):
        models = ["one", "two", "three"]
        patch_file = json.loads(layer.instructions(models, {"two": {}}))
        self.assertEqual(set(patch_file), {"schema", "mod", "target", "ops"})
        self.assertEqual(patch_file["target"], "common:/changesets/ccs_core_vehicle_nonrpf.meta")
        self.assertEqual(patch_file["schema"], "vise.xml_patch.v1")
        edit, *additions = patch_file["ops"]
        self.assertEqual(edit, {"op": "set_text",
                               "path": "CDataFileMgr__ContentChangeSetDef/fileList/Item[fileType=HANDLING_FILE]/filename",
                               "value": "common:/sdk_addons/vehiclehandling"})
        self.assertEqual(len(additions), 9)
        expected = ["common:/sdk_addons/" + m + suffix + ".zft"
                    for m in models for suffix in ("", "_hi", "_mid")]
        for item, name in zip(additions, expected, strict=True):
            self.assertEqual(item["op"], "append_child")
            self.assertEqual(item["path"], layer.LIST)
            self.assertEqual(item["dedupe_child"], "filename")
            self.assertEqual(item["dedupe_value"], name)
            node = ET.fromstring(item["xml"])
            self.assertEqual(node.findtext("fileType"), "STREAMING_FILE")
            self.assertEqual(node.findtext("filename"), name)
        self.assertEqual(json.loads(layer.instructions(models, {}))["ops"], additions)
        self.assertEqual(json.loads(layer.instructions([], {}))["ops"], [])
        for bad in (["two", "two"], ["../other"], ["bad&xml"], ["bad<xml>"]):
            with self.assertRaises(ValueError):
                layer.instructions(bad, {})
        with self.assertRaises(ValueError):
            layer.instructions(["one"], {"unknown": {}})
