"""Compare complete independent SixNG decodes before allowing the carrier trial."""

from local_paths import EVIDENCE, INDEX, PRIVATE, SIXNG
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import zlib
from extend_stock_package import extend
from stock_loose_package import phoenix_body


def decode_packages(packages):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/"work/index").mkdir(parents=True)
        index = json.loads((INDEX/"packs.json").read_bytes())
        index["entries"] = []
        paths = []
        archive = work/"packs.rpf"
        with archive.open("wb") as file:
            for data in packages:
                file.write(bytes(16-file.tell()%16))
                off = file.tell()
                packed = zlib.compress(data)
                file.write(packed)
                index["entries"].append(dict(id=f"packs.rpf@{off:x}",off=off,csize=len(packed),usize=len(data),
                    streams=[[off,len(packed),len(data)]],kind="resource",sub="7a",ext="r7a"))
                paths.append(work/f"out/meta/packs/{off:x}.json")
        index.update(path=str(archive),size=archive.stat().st_size,mtime=int(archive.stat().st_mtime))
        (work/"work/index/packs.json").write_text(json.dumps(index))
        subprocess.run([SIXNG,"meta","packs","--game",work,
                        "--work",work/"work","--out",work/"out","--dump","--instances"],check=True,capture_output=True)
        return [json.loads(p.read_bytes()) for p in paths]


def verify():
    stock,_ = phoenix_body()
    donor = (PRIVATE/"late-package-inputs-v1/single-record.bin").read_bytes()
    candidate = extend(stock,donor)
    old,source,new = [d["instances"] for d in decode_packages((stock,donor,candidate))]
    for kind,records in old.items():
        if kind!="d25ffb01" and records!=new[kind]:
            raise ValueError("original record changed: "+kind)
    if new["e59aa857"]!=source["e59aa857"]:
        raise ValueError("vehicle's decoded dependencies differ")
    original, = old["d25ffb01"]
    updated, = new["d25ffb01"]
    for field in original:
        if original[field]!=updated[field]:
            a,b = original[field],updated[field]
            if not isinstance(a,list) or len(a)!=34 or b[:-1]!=a or b[-1]!=new["e59aa857"][0]:
                raise ValueError("unexpected root difference: "+field)
            break
    else:
        raise ValueError("missing appended record")
    if any(original[k]!=updated[k] for k in original if k!=field):
        raise ValueError("another root member changed")
    result=dict(originalChildren=34,extendedChildren=35,decodedVehicleMatchesDonor=True,
                originalChildSequencePreserved=True,bytes=len(candidate),sha256=hashlib.sha256(candidate).hexdigest())
    (EVIDENCE/"extended-package-readback.json").write_text(json.dumps(result,indent=2))
    return candidate

if __name__=="__main__":
    verify()
