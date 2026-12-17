"""Compare SixNG metadata fields to a measured registry without assuming field names."""
import argparse
import collections
import json
import re
import mmh3
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("metadata", type=Path)
parser.add_argument("snapshot", type=Path)
parser.add_argument("vise_catalog", type=Path)
args = parser.parse_args()

def joaat(name):
    value = 0
    for byte in name.lower().encode("ascii"):
        value = (value + byte) & 0xffffffff
        value = (value + (value << 10)) & 0xffffffff
        value ^= value >> 6
    value = (value + (value << 3)) & 0xffffffff
    value ^= value >> 11
    return (value + (value << 15)) & 0xffffffff

catalog = {name:int(h,16) for name,h in re.findall(
    r'\{"([^"]+)",\s*"[^"]*",\s*"[^"]*",\s*0x([0-9A-Fa-f]+)ULL',
    args.vise_catalog.read_text(encoding="utf-8"))}
snapshot = json.loads(args.snapshot.read_text(encoding="utf-8-sig"))
if not snapshot["layoutReadable"] or not snapshot["bansheePresent"] or snapshot["readFailures"]:
    raise SystemExit("need a readable stock-world snapshot containing the Banshee")
observed = {int(v["hash"], 16) for v in snapshot["vehicles"]}
results = []
for path in sorted(args.metadata.glob("*.json")):
    obj = json.loads(path.read_text(encoding="utf-8"))
    rows = obj.get("instances", {}).get("e59aa857", [])
    if not rows:
        continue
    values = collections.defaultdict(set)
    values["modelName/mm3-low64"] = {mmh3.hash64(row["modelName"].lower().encode(), signed=False)[0] for row in rows if row.get("modelName")}
    values["gameName32/vise-name/model64"] = {h for name,h in catalog.items() if joaat(name) in {row.get("gameName", row.get("120e5836")) for row in rows}}
    for row in rows:
        for field, value in row.items():
            if isinstance(value, str) and len(value) == 16:
                try:
                    values[field].add(int(value, 16))
                except ValueError:
                    pass
    results.append((obj["id"], len(rows), values))
print(json.dumps({
    "snapshotVehicles": len(observed),
    "resourcesByRecordCount": dict(collections.Counter(n for _, n, _ in results)),
    "mergedTables": [
        {"resource": name, "records": n, "fieldsMatchingLiveVehicleHashes": {
            field: {"uniqueValues": len(hashes), "intersection": len(observed & hashes),
                    "absentFromTable": len(observed-hashes), "absentFromRuntime": len(hashes-observed)}
            for field, hashes in fields.items() if observed & hashes}}
        for name,n,fields in results if n>1]}, indent=2))
