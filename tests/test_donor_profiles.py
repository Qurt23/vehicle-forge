import os
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from vehicle_runtime import donor_profiles as profiles


def entry(model, donor):
    return dict(modelId=model, donor=donor, privateHandlingInfo=True,
                componentCatalog=dict(binding="startup", profile=donor))


class DonorProfiles(unittest.TestCase):
    def test_order_and_shared_donor(self):
        rows = [entry("a", "schafter3"), entry("b", "italirsx"),
                entry("c", "phoenix"), entry("d", "schafter3")]
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ), patch.dict(profiles.DONOR_DIGESTS):
            for donor in ("phoenix", "schafter3", "italirsx"):
                path = Path(tmp) / donor
                path.write_bytes(donor.encode())
                if donor != "phoenix":
                    os.environ[f"VEHICLE_FORGE_{donor.upper()}_CATALOG"] = str(path)
                    profiles.DONOR_DIGESTS[donor] = sha256(donor.encode()).hexdigest()
            for order in (rows, rows[::-1]):
                families, catalogs = profiles.resolve(order, Path(tmp) / "phoenix")
                self.assertEqual(len(catalogs), 3)
                for row in rows:
                    self.assertEqual(catalogs[families[row["modelId"]]], row["donor"].encode())

    def test_reject_invalid_profiles_before_reading(self):
        row = entry("a", "schafter3")
        for rows in ([row, row], [entry("a", "../invalid")],
                     [dict(row, privateHandlingInfo=False)], [dict(row, donor="italirsx")],
                     [dict(row, componentCatalog=None)]):
            with self.assertRaises(ValueError):
                profiles.resolve(rows, None)

    def test_missing_and_wrong_catalog(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, clear=True):
            rows = [entry("a", "italirsx")]
            with self.assertRaisesRegex(ValueError, "VEHICLE_FORGE_ITALIRSX_CATALOG"):
                profiles.resolve(rows, None)
            path = Path(tmp) / "wrong"
            path.write_bytes(b"wrong")
            os.environ["VEHICLE_FORGE_ITALIRSX_CATALOG"] = str(path)
            with self.assertRaisesRegex(ValueError, "Unexpected component catalog"):
                profiles.resolve(rows, None)

    def test_stock_handling_allowed_for_phoenix(self):
        self.assertTrue(profiles.compatible(dict(entry("a", "phoenix"), privateHandlingInfo=False)))
        self.assertEqual(profiles.resolve([], None), ({}, {}))


    @unittest.skipUnless(os.environ.get("FORGE_TEST_DATA_ARCHIVE"), "requires local handling archive")
    def test_mixed_handling_rows(self):
        import struct
        import handling_catalog as h
        stock = h.original(Path(os.environ["FORGE_TEST_DATA_ARCHIVE"]))
        families = {"trial_z": "phoenix", "trial_b": "italirsx", "trial_a": "schafter3"}
        with self.assertRaisesRegex(ValueError, "Incomplete handling"):
            h.extend(stock, families, source={"trial_z": "phoenix"})
        result = h.extend(stock, list(families), source=families)
        self.assertEqual(result, h.extend(stock, reversed(families), source=families))
        blocks = h.split(result)
        for i, name in enumerate(sorted(families), 1097):
            donor = families[name]
            row = i * 72
            self.assertEqual(struct.unpack_from("<I", blocks[79], row+8)[0], h.hash32(name))
            count, _, ptr = struct.unpack_from("<IIQ", blocks[79], row+16)
            self.assertEqual(count, 7 if donor == "schafter3" else 8)
            refs = struct.unpack_from(f"<{count}Q", blocks[7], ptr >> 20)
            mass, = [struct.unpack_from("<f", blocks[65], (r >> 20)+8)[0]
                     for r in refs if (r & 0xfffff) == 65]
            self.assertEqual(mass, {"phoenix": 1660, "schafter3": 2250, "italirsx": 1770}[donor])
