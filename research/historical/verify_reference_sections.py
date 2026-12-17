"""Verify recovered physical pages against SixNG's independently exported buffers."""
import argparse
import hashlib
import json
from pathlib import Path
from resource_packer import ResourcePacker


def verify(archive, manifest, directory):
    model = json.loads((directory / "model.json").read_bytes())
    ref, = (r for r in manifest["resources"] if r["id"] == model["source"]["id"])
    _, streams = ResourcePacker.extract_streams(archive, ref)
    system, graphics, virtual, physical = ResourcePacker.reconstruct_sections(
        streams, (directory / "sys.bin").read_bytes())
    ranges = []
    for record, filename in zip(model["drawable"]["buffers"], model["buffer_files"], strict=True):
        offset, size = record["gfx_off"], record["bytes"]
        dump = (directory / filename).read_bytes()
        if offset < 0 or size <= 0 or offset + size > len(graphics) or len(dump) != size:
            raise ValueError(f"invalid physical buffer range {filename}")
        if graphics[offset:offset+size] != dump:
            raise ValueError(f"physical buffer mismatch {filename}")
        ranges.append((offset, offset + size))
    # Take the complement of the union. A section-end sentinel includes trailing
    # bytes even when no exported buffer reaches the end of the last page.
    gaps = []
    physical_boundaries = set()
    boundary = 0
    for member in streams[virtual:]:
        boundary += len(member)
        physical_boundaries.add(boundary)
    covered = 0
    end = 0
    for start, stop in [*sorted(ranges), (len(graphics), len(graphics))]:
        if end < start:
            gap = graphics[end:start]
            gaps.append(dict(start=end, stop=start, length=len(gap),
                             nonzeroBytes=len(gap) - gap.count(0),
                             endsAt16ByteAlignment=start % 16 == 0,
                             endsAtPhysicalBlockBoundary=start in physical_boundaries))
        covered += max(0, stop - max(start, end))
        end = max(end, stop)
    return dict(name=model["name"], id=ref["id"], virtualSize=len(system), physicalSize=len(graphics),
                virtualBlocks=virtual, physicalBlocks=physical, checkedBuffers=len(ranges),
                verifiedPhysicalBytes=covered, uncoveredBytes=sum(g["length"] for g in gaps),
                physicalGaps=gaps, virtualSha256=hashlib.sha256(system).hexdigest(),
                physicalSha256=hashlib.sha256(graphics).hexdigest())

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("archive","manifest","models"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    manifest = json.loads(a.manifest.read_bytes())
    print(json.dumps([verify(a.archive, manifest, d.parent) for d in sorted(a.models.glob("*/model.json"))], indent=2))
