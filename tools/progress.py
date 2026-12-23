"""Validate the evidence registry and render deterministic README dashboard assets."""
import argparse
import ast
from collections import Counter
import html
import json
import os
from pathlib import Path, PurePosixPath
import re
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parents[1]
STATES = {
    "not_implemented": "Not implemented",
    "in_development": "In development",
    "implemented": "Implemented",
    "automated_test_validated": "Automated test validated",
    "native_gameplay_validated": "Native gameplay validated",
}
FULFILLED = set(list(STATES)[2:])
IDENTIFIER = re.compile(r"[a-z][a-z0-9-]*\Z")
ISSUE = re.compile(r"(?:(vehicle-forge|vise-forge))?#([1-9][0-9]*)(?:#issuecomment-([1-9][0-9]*))?\Z")
SHA = re.compile(r"[0-9a-f]{40}\Z")
REPOSITORY = "https://github.com/zexrox/vehicle-forge"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def source_file(root, name):
    require(isinstance(name, str) and "\\" not in name and ":" not in name and not name.startswith("/")
            and ".." not in PurePosixPath(name).parts, f"Invalid file: {name}")
    path = root / name
    require(path.resolve().is_relative_to(root.resolve()) and path.is_file(), f"Missing or invalid evidence file: {name}")
    return path


def test_exists(root, reference):
    name, separator, method = reference.partition("::")
    require(separator and method.startswith("test_") and name.startswith(("tests/", "studio/")),
            f"Invalid test reference: {reference}")
    tree = ast.parse(source_file(root, name).read_text(encoding="utf-8-sig"))
    methods = [node for cls in tree.body if isinstance(cls, ast.ClassDef)
               for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == method]
    require(len(methods) == 1, f"Missing or ambiguous test reference: {reference}")


def validate(registry, root=ROOT, issue_checker=None):
    require(isinstance(registry, dict) and registry.get("schema") == 1
            and isinstance(registry.get("audited_revision"), str) and SHA.fullmatch(registry["audited_revision"]),
            "Invalid registry schema or audited revision")
    categories = registry.get("categories")
    require(isinstance(categories, list) and categories, "Registry must contain categories")
    ids = set()
    checked_tests = set()
    checked_issues = set()
    for category in categories:
        require(isinstance(category, dict), "Invalid category")
        cid = category.get("id", "")
        require(isinstance(cid, str) and IDENTIFIER.fullmatch(cid) and cid not in ids, f"Invalid or duplicate category: {cid}")
        ids.add(cid)
        for key in ("title", "group"):
            require(isinstance(category.get(key), str) and category[key].strip(), f"{cid}: missing {key}")
        criteria = category.get("criteria")
        require(isinstance(criteria, list) and criteria, f"{cid}: empty criteria")
        criterion_ids = set()
        for criterion in criteria:
            require(isinstance(criterion, dict), f"{cid}: invalid criterion")
            key = criterion.get("id", "")
            require(isinstance(key, str) and IDENTIFIER.fullmatch(key) and key not in criterion_ids, f"{cid}: invalid or duplicate criterion {key}")
            criterion_ids.add(key)
            state = criterion.get("state")
            require(isinstance(state, str) and state in STATES and type(criterion.get("native_required")) is bool,
                    f"{cid}/{key}: invalid state or native applicability")
            require(isinstance(criterion.get("title"), str) and criterion["title"].strip(), f"{cid}/{key}: missing title")
            evidence = criterion.get("evidence", {})
            require(isinstance(evidence, dict) and isinstance(evidence.get("summary"), str) and evidence["summary"].strip(),
                    f"{cid}/{key}: missing scope/limitations")
            for field in ("files", "tests", "issues"):
                values = evidence.get(field)
                require(isinstance(values, list) and all(isinstance(v, str) for v in values)
                        and len(set(values)) == len(values), f"{cid}/{key}: invalid {field}")
            require(evidence["files"], f"{cid}/{key}: missing documented evidence")
            for name in evidence["files"]:
                source_file(root, name)
            if state == "automated_test_validated":
                require(evidence["tests"], f"{cid}/{key}: automated state requires named tests")
            if state == "native_gameplay_validated":
                require(criterion["native_required"], f"{cid}/{key}: native evidence for non-native criterion")
                require(isinstance(evidence.get("native_scope"), str) and evidence["native_scope"].strip(),
                        f"{cid}/{key}: native validation requires explicit documented scope")
            for reference in evidence["tests"]:
                if reference not in checked_tests:
                    test_exists(root, reference)
                    checked_tests.add(reference)
            for reference in evidence["issues"]:
                require(ISSUE.fullmatch(reference), f"Invalid issue/PR reference: {reference}")
                if issue_checker and reference not in checked_issues:
                    issue_checker(reference)
                    checked_issues.add(reference)


def check_issue(reference):
    match = ISSUE.fullmatch(reference)
    repo, number, comment = match.groups()
    base = f"https://api.github.com/repos/zexrox/{repo or 'vehicle-forge'}/issues"
    url = f"{base}/comments/{comment}" if comment else f"{base}/{number}"
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                                  "User-Agent": "VehicleForge-progress",
                                                  "Authorization": "Bearer " + os.environ["GH_TOKEN"]})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            data = json.load(response)
            valid = data.get("issue_url") == f"{base}/{number}" if comment else data.get("number") == int(number)
            require(valid, f"Invalid issue/PR or comment: {reference}")
    except urllib.error.HTTPError as error:
        raise ValueError(f"Unable to verify {reference}: HTTP {error.code}") from error


def last_green_revision():
    request = urllib.request.Request(
        "https://api.github.com/repos/zexrox/vehicle-forge/actions/workflows/windows.yml/runs?branch=main&event=push&status=success&per_page=1",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "VehicleForge-progress",
                 "Authorization": "Bearer " + os.environ["GH_TOKEN"]})
    with urllib.request.urlopen(request, timeout=20) as response:
        runs = json.load(response)["workflow_runs"]
    return runs[0]["head_sha"] if runs else None


def effective(criterion, results):
    state = criterion["state"]
    tests = criterion["evidence"]["tests"]
    if not tests or results is None:
        return state, "Recorded evidence (no current test results)" if tests else "Documented evidence"
    statuses = [result.get("tests", {}).get(test, "missing")
                for result in results.values() for test in tests]
    if "failed" in statuses:
        return ("in_development" if state in FULFILLED else state), "Linked regression failed"
    if any(status != "passed" for status in statuses) or not statuses:
        return ("implemented" if state == "automated_test_validated" else state), "Linked test skipped or unavailable"
    return state, "All linked tests passed"


def measure(category, results=None):
    rows = [(criterion, *effective(criterion, results)) for criterion in category["criteria"]]
    done = sum(state in FULFILLED for _, state, _ in rows)
    native = sum(state == "native_gameplay_validated" for _, state, _ in rows)
    eligible = sum(criterion["native_required"] for criterion, _, _ in rows)
    return dict(rows=rows, done=done, total=len(rows), native=native, eligible=eligible,
                percent=(100 * done + len(rows) // 2) // len(rows))


def overall(categories):
    """Count each criterion exactly once, including currently unfinished work."""
    done = total = native = eligible = 0
    for m in categories:
        done += m["done"]
        total += m["total"]
        native += m["native"]
        eligible += m["eligible"]
    return dict(done=done, total=total, native=native, eligible=eligible,
                percent=(100 * done + total // 2) // total)


def revision_label(revision):
    return revision[:12]


def ci_label(results, ci):
    if results is None:
        return f"Regression status: {ci} (no per-test results)"
    counts = Counter(outcome for result in results.values() for outcome in result.get("tests", {}).values())
    available = sum(bool(result.get("tests")) for result in results.values())
    label = "Local regression" if set(results) == {"local"} else "CI cumulative executions"
    return f"{label}: {ci} | {counts['passed']:,} passed, {counts['failed']:,} failed, {counts['skipped']:,} skipped ({available}/{len(results)} runs)"


def svg(registry, revision, results=None, ci="not recorded", last_validated=None):
    groups = {}
    measures = {}
    for category in registry["categories"]:
        groups.setdefault(category["group"], []).append(category)
        measures[category["id"]] = measure(category, results)
    columns = [[], []]
    heights = [0, 0]
    for group, categories in groups.items():
        index = min(range(2), key=lambda i: heights[i])
        columns[index].append((group, categories))
        heights[index] += 29 + 44 * len(categories) + 10
    width, height = 1000, 100 + max(heights) - 8
    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title description">',
             '<title id="title">Vehicle Forge development progress</title>',
             '<desc id="description">Implementation completion and distinct native gameplay evidence by category. Read the detailed report for acceptance criteria.</desc>',
             f'<rect x="0.5" y="0.5" width="{width-1}" height="{height-1}" rx="12" fill="#17212b" stroke="#546577"/>',
             '<g font-family="Segoe UI, Arial, sans-serif">']
    def text(x, y, value, size=14, color="#e5edf3", weight=400, anchor="start"):
        lines.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{html.escape(str(value))}</text>')
    text(24, 31, "Development progress", 23, "#f1f7fa", 650)
    totals = overall(measures.values())
    text(355, 31, f"{totals['done']} of {totals['total']} criteria met ({totals['percent']}%)", 17, "#76e0d1", 600)
    prefix = "Local preview on base" if results is None or set(results) == {"local"} else "Source"
    text(976, 31, f"{prefix} {revision_label(revision)}", 13, "#a9c1cd", anchor="end")
    text(976, 75, f"Last green CI {revision_label(last_validated) if last_validated else 'unknown'}", 13, "#a9c1cd", anchor="end")
    text(24, 54, "Implementation = fulfilled criteria  |  Native = gameplay-validated / native-required", 14, "#b8cbd7")
    text(24, 75, ci_label(results, ci), 13, "#a9c1cd")
    for col, groups_in_column in enumerate(columns):
        x = 24 + col * 488
        y = 104
        for group, categories in groups_in_column:
            text(x, y, group, 15, "#76e0d1", 650)
            y += 22
            for category in categories:
                m = measures[category["id"]]
                text(x, y, category["title"], 14, weight=550)
                text(x+464, y, f"{m['percent']}%  ({m['done']}/{m['total']})", 14, anchor="end")
                lines.append(f'<rect x="{x}" y="{y+9}" width="310" height="9" rx="4.5" fill="#445261"/>')
                if m["done"]:
                    color = "#62d994" if m["percent"] == 100 else "#5bd3c4"
                    lines.append(f'<rect x="{x}" y="{y+9}" width="{310*m["done"]/m["total"]:.2f}" height="9" rx="4.5" fill="{color}"/>')
                native = f"Native {m['native']}/{m['eligible']}" if m["eligible"] else "Native n/a"
                text(x+464, y+18, native, 12, "#b8cbd7", anchor="end")
                y += 44
            y += 17
    lines.extend(["</g>", "</svg>"])
    return "\n".join(lines) + "\n"


def md_escape(value):
    return value.replace("|", "\\|").replace("\n", " ")


def report(registry, revision, results=None, ci="not recorded", last_validated=None):
    local = results is None or set(results) == {"local"}
    base = "../.." if local else f"{REPOSITORY}/blob/{revision}"
    label = "Unpublished working tree based on" if local else "Source revision"
    totals = overall(measure(c, results) for c in registry["categories"])
    lines = ["# Development progress", "",
             f"**{totals['done']} of {totals['total']} criteria met ({totals['percent']}%)** · "
             f"Native observations cover {totals['native']} of {totals['eligible']} applicable criteria.", "",
             f"[Illustrated Quick Start]({base}/docs/QUICK_START.md) · [Compatibility]({base}/docs/RUNNER_PROFILES.md) · "
             f"[Roadmap]({base}/ROADMAP.md) · [Credits]({base}/CREDITS.md)", "",
             ("The local source preview awaits approval. After publication use " if local else "Use ") +
             f"[GitHub Code → Download ZIP]({REPOSITORY}/archive/refs/heads/main.zip). "
             "Upgrades use fresh extraction. The built-in reader supports selected OPEN GTA V vehicle layouts. "
             "Existing converted projects and GLB/glTF remain available.", "",
             f"{label} [{revision}]({REPOSITORY}/commit/{revision}).",
             f"Registry base [{registry['audited_revision']}]({REPOSITORY}/commit/{registry['audited_revision']}).",
             f"Last green CI [{last_validated}]({REPOSITORY}/commit/{last_validated})." if last_validated else "Last green CI unavailable.",
             "", ci_label(results, ci), "", f"[Dashboard](dashboard.svg) · [Methodology]({base}/docs/PROGRESS.md)", "",
             "Every criterion has equal weight. Historical native observations apply to the documented vehicle, provider and build. "
             "The percentages measure implementation coverage. They do not predict release readiness.", "",
             "## Category totals", ""]
    for category in registry["categories"]:
        m = measure(category, results)
        native = f"{m['native']}/{m['eligible']}" if m["eligible"] else "n/a"
        lines.append(f"- **{category['title']}** · {m['percent']}% ({m['done']}/{m['total']}) · Native {native}")
    for category in registry["categories"]:
        lines += ["", f"## {category['title']}"]
        for criterion, state, assessment in measure(category, results)["rows"]:
            e = criterion["evidence"]
            links = [f"[{name}]({base}/{name})" for name in e["files"]]
            links += [f"[`{ref.split('::')[1]}`]({base}/{ref.split('::')[0]})" for ref in e["tests"]]
            for ref in e["issues"]:
                repo, number, comment = ISSUE.fullmatch(ref).groups()
                fragment = f"#issuecomment-{comment}" if comment else ""
                links.append(f"[{ref}](https://github.com/zexrox/{repo or 'vehicle-forge'}/issues/{number}{fragment})")
            scope = md_escape(e["summary"])
            if e.get("native_scope"):
                scope += " **Native scope** — " + md_escape(e["native_scope"])
            scope += " · " + " · ".join(links)
            native = "" if criterion["native_required"] else " (offline)"
            recorded = STATES[criterion["state"]]
            lines += ["", f"### {md_escape(criterion['title'])}{native}", "",
                      f"**{STATES[state]}** · {assessment}. Recorded state was {recorded.lower()}.",
                      "", scope]
    return "\n".join(lines) + "\n"


def load_results(folder, expected):
    if folder is None:
        return None
    results = {}
    for run in expected:
        path = folder / run / "results.json"
        if path.is_file():
            result = json.loads(path.read_text(encoding="utf-8"))
            require(type(result.get("success")) is bool and isinstance(result.get("tests"), dict),
                    f"Malformed test results: {run}")
            require(all(value in {"passed", "failed", "skipped"} for value in result["tests"].values()),
                    f"Unexpected test outcome: {run}")
            require(not result["success"] or (result["tests"] and "failed" not in result["tests"].values()),
                    f"Inconsistent successful test results: {run}")
            results[run] = result
        else:
            results[run] = {"tests": {}, "success": False}
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=ROOT / "docs/progress.json")
    parser.add_argument("--revision", required=True)
    parser.add_argument("--results", type=Path)
    parser.add_argument("--runs", nargs="+", default=["local"])
    parser.add_argument("--ci", default="not recorded", choices=["not recorded", "passed", "failed", "incomplete"])
    parser.add_argument("--output", type=Path, default=ROOT / "docs/progress")
    parser.add_argument("--check-github", action="store_true")
    parser.add_argument("--last-validated", help="Last source revision with all public CI jobs green.")
    args = parser.parse_args()
    require(SHA.fullmatch(args.revision), "Source revision must be a full Git SHA")
    registry = json.loads(args.registry.read_text(encoding="utf-8"))
    validate(registry, issue_checker=check_issue if args.check_github else None)
    results = load_results(args.results, args.runs)
    require(args.ci != "passed" or results is not None and all(r["success"] for r in results.values()),
            "Passed CI requires successful results from all expected runs")
    last_validated = args.last_validated
    if args.check_github:
        last_validated = args.revision if args.ci == "passed" else last_green_revision()
    if last_validated is not None:
        require(SHA.fullmatch(last_validated), "Last validated revision must be a full Git SHA")
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "dashboard.svg").write_bytes(svg(registry, args.revision, results, args.ci, last_validated).encode("utf-8"))
    (args.output / "report.md").write_bytes(report(registry, args.revision, results, args.ci, last_validated).encode("utf-8"))


if __name__ == "__main__":
    main()
