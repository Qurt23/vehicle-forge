import math
import os
from pathlib import Path
import struct
import unittest
from unittest.mock import patch

import numpy as np

from collision_fit import compare_levels, describe, offsets, read_envelope
from reference_fragment import FragmentView, ReferenceFragment, VIRTUAL


def fixture():
    # A translated, obliquely rotated box. Two opposite corners miss the lateral extrema.
    buf = bytearray(768)
    for slot, target in ((16,64),(24,112),(40,192),(96,272),(240,512),
                         (384,448),(392,576),(448,512)):
        struct.pack_into("<Q", buf, slot, VIRTUAL+target)
    struct.pack_into("<4H", buf, 48, 1,1,1,1)
    struct.pack_into("<2H", buf, 424, 1,1)
    buf[288] = 6
    q = math.sqrt(.5)
    struct.pack_into("<16f", buf, 576, q,q,0,0, -q,q,0,0, 0,0,1,0, 1,2,3,1)
    for slot, xyz in ((160,(-1,0,2)), (176,(3,4,4)),
                      (544,(2,1,1)), (560,(-2,-1,-1)),
                      (304,(1+3*q,2+3*q,4)), (320,(1-3*q,2-3*q,2))):
        struct.pack_into("<3f", buf, slot, *xyz)
    return FragmentView(buf,b"")


class CollisionFit(unittest.TestCase):
    def test_projected_box_and_signed_axes(self):
        count, physical, visual = read_envelope(fixture())
        self.assertEqual(count,1)
        self.assertAlmostEqual(physical[0,0],1-3*math.sqrt(.5),places=6)
        self.assertIn("collision",describe(offsets(physical,visual)))
        self.assertIn("visual",describe(offsets(visual,physical)))
        self.assertEqual(offsets(np.array([[-1,-2,-3],[4,5,6]]),np.zeros((2,3))),
                         dict(left=1,rear=2,bottom=3,right=4,front=5,top=6))
        self.assertIn("below",describe(offsets(physical,physical)))

    def test_missing_children_or_corrupt_transform(self):
        for slot, fmt, value in [(16,"Q",0), (384,"Q",VIRTUAL+765), (240,"Q",VIRTUAL+500),
                                 (424,"H",2), (266,"H",1), (560,"f",3.), (304,"f",40.),
                                 (576,"f",float("nan")), (576,"f",2.), (160,"f",float("inf"))]:
            with self.subTest(slot=slot,value=value):
                f = fixture()
                struct.pack_into("<"+fmt, f.v, slot, value)
                with self.assertRaisesRegex(ValueError,"(?i)collision"):
                    read_envelope(f)

    def test_lod_disagreement_rejects_physics_changes_only(self):
        base = count, bounds, visible = read_envelope(fixture())
        self.assertEqual(len(compare_levels([base,base,(count,bounds,visible+1)])),3)
        for different in ((2,bounds,visible), (count,bounds+.05,visible)):
            with self.assertRaisesRegex(ValueError,"detail levels"):
                compare_levels([base,different,base])

    def test_clearance(self):
        import import_rules
        import project
        from fit_scene import auto_fit
        from donor_profiles import PINS, TIERS
        path = project.ROOT / "examples/kiri86/kiri86.glb"
        doc, blob = project.read_geometry_source(path)
        p = project.new(path)
        cfg = p["config"]
        cfg.update(auto_fit(doc,blob,cfg))
        a = import_rules.Analysis(p,doc,blob)
        a.key = "fit.clearance"
        a.selected_path = path
        a.selected_reference = dict(source_sha256=PINS[p["template"]][TIERS.index("")],
            wheel_mounts=[dict(bone="wheel_"+k,centre=[x,y,0]) for k,x,y in
                          (("lf",-1,2),("rf",1,2),("lr",-1,-2),("rr",1,-2))])
        with patch("reference_fragment.ReferenceFragment",return_value=fixture()):
            import_rules.clearance(a)
        row = a.data["clearance"]
        self.assertEqual(row["children"],1)
        self.assertGreater(row["estimatedOffsets"]["front"],row["estimatedOffsets"]["rear"])
        self.assertGreater(row["estimatedOffsets"]["top"],row["estimatedOffsets"]["bottom"])
        self.assertIn("contact", a.rows[0]["action"])
        self.assertEqual(a.rows[0]["severity"],"Info")

    @unittest.skipUnless(os.environ.get("FORGE_TEST_PHOENIX_DIR"),"Prepared donor required")
    def test_prepared_composites(self):
        from donor_profiles import TIERS, PINS, pinned_reference
        from reference_data import extract
        folder = Path(os.environ["FORGE_TEST_PHOENIX_DIR"])
        checked = 0
        for donor in PINS:
            if not any((folder/(donor+tier+".zft")).exists() for tier in TIERS):
                continue
            with self.subTest(donor=donor):
                levels = []
                for tier in TIERS:
                    path = folder / (donor+tier+".zft")
                    pinned_reference(donor,tier,extract(path))
                    fragment = ReferenceFragment(path)
                    levels.append(read_envelope(fragment))
                    struct.pack_into("<Q",fragment.v,fragment.ptr(40)+48,0)
                    with self.assertRaisesRegex(ValueError,"collision dependency"):
                        read_envelope(fragment)
                self.assertEqual(len(compare_levels(levels)),len(TIERS))
                checked += 1
        self.assertGreater(checked,0)
