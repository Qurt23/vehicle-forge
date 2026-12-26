from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from project import digest, save
from vehicle_runtime import stock_vfs as vfs


class OriginalStreamTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.provider = self.root / "provider"
        self.layer = self.root / "mods"
        self.source(["model_a", "model_b"], ["model_b"])

    def source(self, models, private):
        self.keys = vfs.stream_keys(models, private)
        self.revisions = dict.fromkeys(models, "0" * 64)
        self.files = {"sdk_addons/" + name: name for name in self.keys}
        self.files["resources.tsv"] = "".join(f"{n}\t{v}\n" for n, v in self.keys.items())
        self.files.update({"vehicles.lang": "", "startup.deflate": "private"})
        declarations = "".join(
            f"<Item><filename>common:/sdk_addons/{name}</filename><fileType>STREAMING_FILE</fileType></Item>"
            for name in self.keys if name.endswith(".zft"))
        if private:
            self.files[vfs.HANDLING] = "handling"
            declarations += ("<Item><filename>common:/sdk_addons/vehiclehandling</filename>"
                             "<fileType>HANDLING_FILE</fileType></Item>")
        self.files[vfs.CHANGESET] = f"<root><fileList>{declarations}</fileList></root>"
        self.index = {"models": models, "revisions": self.revisions, "body": "verified",
                      "handling": {key: {} for key in private}}
        self.publish()

    def publish(self):
        for name, value in self.files.items():
            dest = self.provider / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(value.encode())
        self.index["stagedFiles"] = {name: digest(self.provider / name) for name in self.files}
        self.index["handlingDigest"] = self.index["stagedFiles"].get(vfs.HANDLING)
        save(self.provider / "index.json", self.index)

    def stage(self):
        return vfs.stage_layer(self.provider, self.layer, body="verified", revisions=self.revisions)

    def test_isolated_stream_set_with_private_and_legacy_handling(self):
        layer = self.stage()
        self.assertEqual(len(layer), 2 * len(self.keys) + 3)
        self.assertEqual({name for name in self.keys}, {p.name for p in (self.layer / "stream/addon").iterdir()})
        self.assertEqual((self.layer / "common/sdk_addons/vehiclehandling").read_bytes(), b"handling")
        self.assertFalse(any(f.endswith(".rpf") for f in layer))
        self.assertIn("allow_rpf_overrides=false", vfs.VFS_OPTIONS)
        with self.assertRaisesRegex(ValueError, "fresh isolated"):
            self.stage()

    def test_changed_or_extra_resource_and_stale_body(self):
        (self.provider / vfs.HANDLING).write_bytes(b"other")
        with self.assertRaises(ValueError):
            self.stage()
        self.index["body"] = "stale"
        self.publish()
        with self.assertRaises(ValueError):
            self.stage()
        self.index["body"] = "verified"
        self.files["sdk_addons/other.zft"] = "stale"
        self.publish()
        with self.assertRaises(ValueError):
            self.stage()
        self.assertFalse(self.layer.exists())

    def test_reject_duplicate_and_unowned_declarations(self):
        original = self.files["resources.tsv"]
        self.files["resources.tsv"] += original.splitlines()[0] + "\n"
        self.publish()
        with self.assertRaisesRegex(ValueError, "resource index"):
            self.stage()
        self.files["resources.tsv"] = original
        self.files[vfs.CHANGESET] = self.files[vfs.CHANGESET].replace("model_a_hi", "model_a")
        self.publish()
        with self.assertRaisesRegex(ValueError, "fragment declarations"):
            self.stage()
        with self.assertRaises(ValueError):
            vfs.stream_keys(["../bad"], {})
        with self.assertRaises(ValueError):
            vfs.stream_keys(["model", "model_hi"], {})
        with self.assertRaises(ValueError):
            vfs.stream_keys(["model"], {"other"})

    def test_low_disk_space_fails_before_first_layer_copy(self):
        with patch("shutil.disk_usage") as space, patch.object(vfs, "copy_verified", side_effect=AssertionError):
            space.return_value.free = 1
            with self.assertRaisesRegex(ValueError, "Insufficient free space"):
                self.stage()
        self.assertFalse(self.layer.exists())

    def test_interrupted_staging_publishes_nothing(self):
        with patch.object(vfs, "copy_verified", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                self.stage()
        self.assertEqual(list(self.root.iterdir()), [self.provider])

    def test_empty_library_drops_every_override(self):
        self.stage()
        self.provider = self.root / "cleared"
        self.source([], [])
        self.layer = self.root / "next"
        self.assertEqual(self.stage(), {})
        self.assertFalse(list(self.layer.iterdir()))
        self.assertTrue((self.root / "mods/stream/addon").exists())

    def test_match_unique_stream_events_but_never_certify_gameplay(self):
        folder = self.layer / "stream/addon"
        records = []
        expected = {}
        for n, name in enumerate(self.keys):
            event = f"rawIdx={10+n} typeId={3 if name.endswith('.zft') else 11}"
            records.append(f"[stream:bound] {folder/name} ({event} rsc=1)")
            records.append(f"[stream:registered_addon] {folder/name} (registered add-on: {event} strIdx={90+n})")
            expected[name] = 90 + n
        self.assertEqual(vfs.observed_slots(records, folder, self.keys), expected)
        for altered in (records[:-1], records + records[:2], records[1:],
                        [line.replace("typeId=3", "typeId=11") for line in records],
                        [line.replace("strIdx=91", "strIdx=90") for line in records],
                        [line.replace("rawIdx=11", "rawIdx=10") for line in records]):
            with self.assertRaises(ValueError):
                vfs.observed_slots(altered, folder, self.keys)

    def test_atomic_refresh_reuse_removal_and_unmanaged_files(self):
        def prepare():
            return vfs.prepare_launch(self.root, self.provider, self.index)

        self.assertTrue(prepare())
        with patch.object(vfs, "stage_layer", side_effect=AssertionError("unnecessary copy")):
            self.assertFalse(prepare())
        self.provider = self.root / "reduced"
        self.source(["model_b"], ["model_b"])
        with patch("vehicle_runtime.core.save", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                prepare()
        self.assertTrue((self.layer / "stream/addon/model_a.zft").exists())
        self.assertTrue(prepare())
        self.assertFalse((self.layer / "stream/addon/model_a.zft").exists())
        foreign = self.layer / "my_file.zft"
        foreign.write_bytes(b"keep")
        with self.assertRaisesRegex(ValueError, "changed"):
            prepare()
        self.assertEqual(foreign.read_bytes(), b"keep")
