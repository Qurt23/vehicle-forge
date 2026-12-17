"""Join native pixel-shader texture picks to operations that changed sampled framebuffer cells."""
import argparse
import json
from pathlib import Path
import re


def describe(report, program):
    info=json.loads(report.read_bytes())
    folder=Path(info["drawCapture"])
    cells_file,=folder.glob("frame-*-cells.txt")
    frame=int(cells_file.stem.split("-")[1])
    rows=Path(info["texturePicks"]).read_text(errors="replace").splitlines()
    picks={}
    for line in rows:
        hit=re.search(r'presented=(\d+) program="([0-9a-f]+)" table=(0x[0-9a-f]+) offset=(\d+) slot=(\d+)',line)
        if not hit or hit[2]!=program or int(hit[1])>frame:continue
        shape=re.search(r'holds D3D12_RESOURCE_DIMENSION\((\d+)\) (\d+)x(\d+)x(\d+) levels (\d+) format (\d+)',line)
        key=(int(hit[3],16),int(hit[4]))
        picks[key]=dict(slot=int(hit[5]),description=list(map(int,shape.groups())) if shape else None,
                        presented=int(hit[1]),copyDrained="first copy drained" in line)
    changed={int(l.split()[0]):list(map(int,re.findall(r' (\d+):',l))) for l in cells_file.read_text().splitlines() if re.match(r'^\d+ ',l)}
    text=(folder/f"frame-{frame}-ops.txt").read_text(errors="replace")
    matches=[]
    for op in re.finditer(r'^(\d+) list .*?(?=^\d+ list |\Z)',text,re.M|re.S):
        n=int(op[1])
        if n not in changed or f'pixel {program}]' not in op[0]:continue
        stage=re.search(rf' \| {program}:.*?u14=(0x[0-9a-f]+)',op[0],re.S)
        view=re.search(rf'{program} Srv s0\+688: [^"]*? at (0x[0-9a-f]+)',op[0])
        if not (stage and view):continue
        addr=int(stage[1],16)+int(view[1],16)
        matches.append(dict(op=n,draw=op[0].split('targets')[0].strip(),cells=changed[n],table=hex(addr),
                            textureSlots={k[1]:v for k,v in picks.items() if k[0]==addr}))
    return dict(frame=frame,program=program,sampleGrid=[8,6],events=matches,
                matchedReadEvents=[l for l in rows if 'SDK_STORE_PAGE_READ' in l])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("report",type=Path);p.add_argument("program");p.add_argument("output",type=Path)
    a=p.parse_args();a.output.write_text(json.dumps(describe(a.report,a.program),indent=2))
