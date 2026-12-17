"""Summarize paired native checks and registry reads for one private acceptance run."""
import json


def summarize(bin_dir, pid, baseline, target, started_ms):
    samples = []
    membership = []
    for path in bin_dir.glob(f"vehicle-registry-{pid}-[0-9]*.json"):
        row = json.loads(path.read_bytes())
        if row["utcMs"] < started_ms or not row["profileMatched"] or not row["layoutReadable"]:
            continue
        vehicles = {v["hash"]:v for v in row["vehicles"]}
        matched = {h for h,t in baseline.items() if h in vehicles and vehicles[h]["type"] == t}
        membership.append((len(matched),row["utcMs"],matched))
        samples.append(dict(sample=row["sample"],utcMs=row["utcMs"],capacity=row["capacity"],
                            occupied=row["occupied"],readFailures=row["readFailures"],
                            stockMatches=len(matched),custom=vehicles.get(target)))
    samples.sort(key=lambda r:r["utcMs"])
    by_id = {r["sample"]:r for r in samples}
    checks = []
    for path in bin_dir.glob(f"vehicle-registry-{pid}-paired-*.json"):
        pair = json.loads(path.read_bytes())
        if pair["before"] in by_id and pair["after"] in by_id:
            checks.append(dict(startMs=by_id[pair["before"]]["utcMs"],
                               endMs=by_id[pair["after"]]["utcMs"],models=pair["native"]))
    best_count,best_time,best = max(membership,key=lambda r:r[:2],default=(0,None,set()))
    return dict(samples=samples,nativeChecks=sorted(checks,key=lambda r:r["startMs"]),
                baselineCount=len(baseline),bestBaselineMatches=best_count,bestBaselineUtcMs=best_time,
                unmatchedInBestSample=sorted(baseline.keys()-best))
