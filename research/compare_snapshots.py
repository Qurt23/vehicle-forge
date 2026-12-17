"""Compare complete live snapshots by full model hash and classification."""
import argparse
import collections
import json
from pathlib import Path
import mmh3

def load(path):
    snap = json.loads(path.read_text(encoding="utf-8-sig"))
    if not (snap["profileMatched"] and snap["layoutReadable"] and snap["bansheePresent"]) or snap["readFailures"]:
        raise ValueError(f"incomplete snapshot: {path}")
    rows=snap["vehicles"]
    values={int(v["hash"],16):v["type"] for v in rows}
    if len(values)!=len(rows):
        raise ValueError("duplicate hash in snapshot")
    return values

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("baseline",type=Path)
    p.add_argument("experiment",type=Path)
    p.add_argument("--model", required=True)
    a=p.parse_args()
    stock,trial=load(a.baseline),load(a.experiment)
    target=mmh3.hash64(a.model.lower().encode(),signed=False)[0]
    added=trial.keys()-stock.keys()
    removed=stock.keys()-trial.keys()
    changed={k for k in stock.keys()&trial.keys() if stock[k]!=trial[k]}
    print(json.dumps({"stock":len(stock),"trial":len(trial),"target":f"{target:016x}",
                      "added":[f"{k:016x}" for k in sorted(added)],
                      "removed":[f"{k:016x}" for k in sorted(removed)],
                      "typeChanges":len(changed),"targetType":trial.get(target),
                      "passed":added=={target} and not removed and not changed and trial[target]==5},indent=2))
