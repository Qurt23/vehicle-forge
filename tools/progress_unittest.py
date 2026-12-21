"""Run unittest discovery and save per-test outcomes without storing logs."""
import argparse
import json
from pathlib import Path
import unittest


class Result(unittest.TextTestResult):
    def __init__(self, *args, folder):
        super().__init__(*args)
        self.folder = folder
        self.outcomes = {}

    def record(self, test, outcome):
        parts = test.id().split(".")
        if len(parts) == 3:
            module, _, method = parts
            self.outcomes[f"{self.folder}/{module}.py::{method}"] = outcome

    def addSuccess(self, test):
        super().addSuccess(test)
        self.record(test, "passed")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.record(test, "failed")

    def addError(self, test, err):
        super().addError(test, err)
        self.record(test, "failed")

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.record(test, "skipped")

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        self.record(test, "skipped")

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        self.record(test, "failed")

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            self.record(test, "failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", choices=["studio", "tests"])
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    suite = unittest.defaultTestLoader.discover(args.folder)
    result = unittest.TextTestRunner(
        verbosity=2, resultclass=lambda *values: Result(*values, folder=args.folder)
    ).run(suite)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result.outcomes, sort_keys=True), encoding="utf-8")
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
