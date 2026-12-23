import copy
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("progress", ROOT / "tools/progress.py")
progress = importlib.util.module_from_spec(spec)
spec.loader.exec_module(progress)


class ProgressTests(unittest.TestCase):
    def setUp(self):
        self.registry = json.loads((ROOT / "docs/progress.json").read_text(encoding="utf-8"))
        self.revision = self.registry["audited_revision"]

    def test_registry_and_deterministic_svg(self):
        progress.validate(self.registry)
        svg = progress.svg(self.registry, self.revision)
        self.assertEqual(svg, progress.svg(self.registry, self.revision))
        root = ET.fromstring(svg)
        self.assertEqual(root.attrib["role"], "img")
        self.assertIn("Native n/a", svg)
        self.assertEqual(progress.report(self.registry, self.revision),
                         progress.report(self.registry, self.revision))

    def test_counts_and_regression(self):
        category = next(c for c in self.registry["categories"] if c["id"] == "steering")
        baseline = progress.measure(category)
        self.assertEqual((baseline["done"], baseline["total"], baseline["native"]), (4, 5, 1))
        criterion = category["criteria"][0]
        tests = criterion["evidence"]["tests"]
        results = {"py312": {"tests": {test: "passed" for test in tests}},
                   "py315": {"tests": {test: "failed" for test in tests}}}
        self.assertEqual(progress.measure(category, results)["done"], baseline["done"] - 1)
        self.assertEqual(progress.effective(criterion, {"run": {"tests": {}}})[0], "implemented")
        unrelated = {"run": {"tests": {**dict.fromkeys(tests, "passed"), "other": "failed"}}}
        self.assertEqual(progress.effective(criterion, unrelated)[0], "automated_test_validated")

    def test_invalid_missing_evidence(self):
        for field, value in (("files", ["missing.md"]), ("tests", ["tests/test_progress.py::test_missing"]),
                             ("issues", ["#0"])):
            registry = copy.deepcopy(self.registry)
            registry["categories"][0]["criteria"][0]["evidence"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                progress.validate(registry)
        registry = copy.deepcopy(self.registry)
        registry["categories"][0]["criteria"][0]["state"] = "complete"
        with self.assertRaises(ValueError):
            progress.validate(registry)

    def test_new_category_and_duplicate_rejected(self):
        registry = copy.deepcopy(self.registry)
        category = copy.deepcopy(registry["categories"][0])
        registry["categories"].append(category)
        with self.assertRaises(ValueError):
            progress.validate(registry)
        category.update(id="new-category", title="New category", group="New group")
        progress.validate(registry)
        self.assertIn("New category", progress.svg(registry, self.revision))

    def test_missing_results_and_issue_check(self):
        with tempfile.TemporaryDirectory() as folder:
            results = progress.load_results(Path(folder), ["py312"])
            self.assertFalse(results["py312"]["success"])
        checked = []
        progress.validate(self.registry, issue_checker=checked.append)
        self.assertIn("#31", checked)
        self.assertEqual(len(checked), len(set(checked)))
        def stale(reference):
            raise ValueError(f"Stale {reference}")
        with self.assertRaises(ValueError):
            progress.validate(self.registry, issue_checker=stale)

    def test_native_scope_and_complete_category(self):
        registry = copy.deepcopy(self.registry)
        native = registry["categories"][0]["criteria"][0]
        native["evidence"].pop("native_scope")
        with self.assertRaises(ValueError):
            progress.validate(registry)
        registry = copy.deepcopy(self.registry)
        category = registry["categories"][0]
        for criterion in category["criteria"]:
            criterion["state"] = "implemented"
        self.assertEqual(progress.measure(category)["percent"], 100)
        self.assertIn("#62d994", progress.svg(registry, self.revision))

    def test_dark_card_contrast(self):
        def luminance(color):
            channels = [int(color[i:i+2], 16)/255 for i in (0, 2, 4)]
            linear = [v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in channels]
            return sum(c*w for c, w in zip(linear, (.2126, .7152, .0722)))
        background = luminance("17212b")
        for foreground in ("e5edf3", "a9c1cd", "b8cbd7", "76e0d1"):
            self.assertGreater((luminance(foreground)+.05)/(background+.05), 4.5)
        svg = ET.fromstring(progress.svg(self.registry, self.revision))
        rect = svg.find("{http://www.w3.org/2000/svg}rect")
        self.assertEqual(rect.attrib["fill"], "#17212b")
        self.assertEqual(int(rect.attrib["width"]), int(svg.attrib["width"])-1)

    def test_result_recorder_distinguishes_outcomes(self):
        module_spec = importlib.util.spec_from_file_location("progress_unittest", ROOT/"tools/progress_unittest.py")
        recorder = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(recorder)

        class Example(unittest.TestCase):
            def test_pass(self):
                pass
            def test_failure(self):
                self.fail("synthetic")
            @unittest.skip("synthetic")
            def test_skip(self):
                pass
            def test_subtest(self):
                with self.subTest(case=1):
                    self.fail("synthetic")

        # Nested classes have a qualified ID; give this disposable fixture a
        # normal discovered test identity, as in the actual subprocess.
        Example.__qualname__ = "Example"
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(Example)
        result = unittest.TextTestRunner(
            stream=io.StringIO(), resultclass=lambda *args: recorder.Result(*args, folder="tests")
        ).run(suite)
        outcomes = {ref.split("::")[1]: status for ref, status in result.outcomes.items()}
        self.assertEqual(outcomes, {"test_pass": "passed", "test_failure": "failed",
                                    "test_skip": "skipped", "test_subtest": "failed"})

    def test_weighted_totals_and_link_targets(self):
        small = dict(done=1, total=1, native=0, eligible=0)
        large = dict(done=0, total=7, native=0, eligible=5)
        self.assertEqual(progress.overall([small, large]),
                         dict(done=1, total=8, native=0, eligible=5, percent=13))
        draft = progress.report(self.registry, self.revision)
        self.assertIn("(../../docs/QUICK_START.md)", draft)
        self.assertIn("Unpublished working tree", draft)
        online = progress.report(self.registry, self.revision, {"checks": {"tests": {}}}, "incomplete")
        self.assertIn(f"/blob/{self.revision}/docs/QUICK_START.md", online)
        self.assertNotIn("Unpublished working tree", online)

    def test_readme_placement(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertLess(readme.index("![Vehicle Forge development progress]"), readme.index("docs/screens/editor.png"))
        self.assertIn("https://raw.githubusercontent.com/zexrox/vehicle-forge/refs/heads/progress-assets/dashboard.svg", readme)


if __name__ == "__main__":
    unittest.main()
