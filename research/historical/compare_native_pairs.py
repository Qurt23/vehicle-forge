"""Compare a pair of slot scans bracketing native calls on one script tick."""
import argparse
import json
from pathlib import Path


def compare(pair_path, baseline=None):
    pair = json.loads(pair_path.read_bytes())
    prefix = pair_path.name.split("paired-")[0]
    def snapshot(key):
        path = pair_path.with_name(prefix + str(pair[key]) + ".json")
        return json.loads(path.read_bytes())
    before, after = snapshot("before"), snapshot("after")
    fields = ("profileMatched", "layoutReadable", "readFailures", "capacity", "occupied", "vehicles")
    stable = all(before[k] == after[k] for k in fields)
    hashes = [int(v["hash"], 16) for v in before["vehicles"]]
    readable = before["layoutReadable"] and before["profileMatched"] and before["readFailures"] == 0
    controls = []
    for row in pair["native"]:
        present = int(row["hash"], 16) in hashes
        controls.append(dict(row, slotPresent=present, agrees=present == (row["valid"] and row["vehicle"])))
    expected = {"phoenix", "banshee", "sultan"}
    positive = {r["name"] for r in controls if r["valid"] and r["vehicle"] and r["slotPresent"]}
    missing = None if baseline is None else len(baseline.difference(hashes))
    passed = (stable and readable and expected <= positive and len(set(hashes)) == len(hashes)
              and all(r["agrees"] for r in controls))
    return dict(missingStockHashes=missing, eligible=passed and missing == 0, sample=pair["before"], stable=stable, readable=readable,
                uniqueHashes=len(set(hashes)), vehicles=len(hashes), occupied=before["occupied"],
                capacity=before["capacity"], controls=controls,
                controlsPassed=passed)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pairs", type=Path, nargs="+")
    parser.add_argument("--baseline", type=Path, required=True)
    args = parser.parse_args()
    stock = json.loads(args.baseline.read_bytes())
    baseline = {int(v["hash"],16) for v in stock["vehicles"]}
    if not stock["profileMatched"] or not stock["layoutReadable"] or stock["readFailures"] or len(baseline) != 327:
        raise ValueError("expected verified 327-vehicle stock baseline")
    results = []
    previous = None
    for p in sorted(args.pairs, key=lambda x: int(x.stem.split("-")[-1])):
        result = compare(p, baseline)
        snap = p.with_name(p.name.split("paired-")[0]+str(result["sample"])+".json")
        hashes = frozenset((r["slot"], r["hash"], r["type"]) for r in json.loads(snap.read_bytes())["vehicles"])
        key = (p.parent, p.name.split("paired-")[0], hashes)
        result["registryReady"] = result["eligible"] and previous == key
        previous = key if result["eligible"] else None
        results.append(result)
    print(json.dumps(results, indent=2))
