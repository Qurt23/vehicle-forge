import argparse
import hashlib
import json
from pathlib import Path
from resource_packer import ResourcePacker

def pack(archive, refs, capture, models, folder):
    folder.mkdir(exist_ok=True)
    report = []
    for entry in capture["entries"]:
        name = entry["name"]
        ref, = (r for r in refs if r["name"] == name)
        system = (models / (name+"_"+ref["id"].split("@")[1]) / "sys.bin").read_bytes()
        _, streams = ResourcePacker.extract_streams(archive, ref)
        virtual, physical, _, _ = ResourcePacker.reconstruct_sections(streams, system)
        blob = ResourcePacker.stored_archive_reference(virtual, physical, entry, capture["expectedVersion"])
        (folder / (name+".zft")).write_bytes(blob)
        report.append(dict(name=name,size=len(blob),sha256=hashlib.sha256(blob).hexdigest(),header=blob[:16].hex()))
    return report

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ("archive","references","capture","models","output"):
        p.add_argument(arg,type=Path)
    a=p.parse_args()
    print(json.dumps(pack(a.archive,json.loads(a.references.read_bytes())["resources"],
                          json.loads(a.capture.read_bytes()),a.models,a.output),indent=2))
