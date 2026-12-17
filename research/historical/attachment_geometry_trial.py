"""Private visual control for separately streamed reference attachments (stored ZFT)."""
import json
import struct
import zlib
from position_buffer import encode_positions
from meshlet_buffer import encode_meshlets
from resource_packer import ResourcePacker


def compile_attachment(row, archive):
    sections = []
    for offset, compressed_size, size in row["streams"]:
        archive.seek(offset)
        chunk = zlib.decompress(archive.read(compressed_size))
        if len(chunk) != size:
            raise ValueError("archive stream size mismatch")
        sections.append(chunk)
    # The map itself may reside in the second virtual page.
    joined = b"".join(sections)
    map_at = struct.unpack_from("<Q", joined, 8)[0] - 0x50000000
    if not 0 <= map_at <= len(joined)-10:
        raise ValueError("invalid attachment block map")
    virtual_pages, physical_pages = joined[map_at+8:map_at+10]
    if not virtual_pages or not physical_pages or virtual_pages+physical_pages != len(sections):
        raise ValueError("attachment page counts disagree with archive streams")
    system = bytearray(b"".join(sections[:virtual_pages]))
    graphics = bytearray(b"".join(sections[virtual_pages:]))

    def pointer(field, base=0x50000000):
        value = struct.unpack_from("<Q", system, field)[0] - base
        if not 0 <= value < (len(system) if base==0x50000000 else len(graphics)):
            raise ValueError("invalid attachment pointer")
        return value

    blocks = pointer(8)
    if blocks+10 > len(system):
        raise ValueError("attachment map exceeds virtual section")
    draw = pointer(24)
    triangle = [(0,0,0),(0.001,0,0),(0,0.001,0)]
    quant, positions = encode_positions(triangle)
    indices = encode_meshlets(triangle, [0,1,2])
    count = 0
    for lod in range(4):
        field=draw+80+8*lod
        if not struct.unpack_from("<Q",system,field)[0]:
            continue
        models=pointer(field)
        for m in range(struct.unpack_from("<H",system,models+8)[0]):
            model=pointer(pointer(models)+8*m)
            for g in range(struct.unpack_from("<H",system,model+16)[0]):
                geom=pointer(pointer(model+8)+8*g)
                vb=pointer(geom+8)
                holder=pointer(geom+64)
                ib=pointer(holder)
                v=pointer(vb+24,0x60000000)
                i=pointer(ib+24,0x60000000)
                word=struct.unpack_from("<I",graphics,v)[0]
                start=(word>>8)*2
                vlen=4*struct.unpack_from("<I",system,vb+8)[0]
                ilen=4*struct.unpack_from("<I",system,ib+8)[0]
                if (word & 255)!=0x42 or not 128<=start<=vlen-len(positions) or v+vlen>len(graphics) or len(indices)>ilen or i+ilen>len(graphics):
                    raise ValueError("unsupported attachment buffer layout")
                graphics[v+96:v+128]=quant
                graphics[v+start:v+start+len(positions)]=positions
                graphics[i:i+len(indices)]=indices
                h,faces,entries=struct.unpack_from("<III",indices)
                struct.pack_into("<HHI",system,holder+8,h&65535,faces,entries<<8|system[holder+12])
                count+=1
    if not count: raise ValueError("no attachment geometry")
    return ResourcePacker.stored_vehicle_fragment(system,graphics),count


def compile_tiers(index, archive, name, destination):
    wanted={name+s for s in ("","_mid","_hi")}
    rows=[r for r in json.loads(index.read_bytes())["entries"] if r.get("name") in wanted and r.get("rtype")=="ft"]
    if {r["name"] for r in rows}!=wanted or len(rows)!=3:
        raise ValueError("expected three unique fragment resources")
    with archive.open("rb") as file:
        prepared={r["name"]:compile_attachment(r,file) for r in rows}
    destination.mkdir()
    for tier,(data,count) in prepared.items():
        (destination/(tier+".zft")).write_bytes(data)
    return {tier:count for tier,(_,count) in prepared.items()}


def compile_damage_panels(index, archive, reference_name, panels, destination, *, exact_attachments=()):
    """Compile the visual meshes of each named detachable panel and its installed variants."""
    import re
    names = "|".join(re.escape(panel) for panel in panels)
    pattern = re.compile(re.escape(reference_name) + rf"_dmg_mod_(?:{names})_[0-9]+(?:_hi|_mid)?")
    exact = {stem + suffix for stem in exact_attachments for suffix in ("", "_hi", "_mid")}
    if any(not re.fullmatch(re.escape(reference_name) + r"_[a-z0-9_]+", stem)
           for stem in exact_attachments):
        raise ValueError("attachment name must belong to the selected reference")
    rows = [r for r in json.loads(index.read_bytes())["entries"]
            if r.get("rtype") == "ft" and (r.get("name") in exact or pattern.fullmatch(r.get("name") or ""))]
    missing = exact.difference(r["name"] for r in rows)
    if missing:
        raise ValueError(f"missing named attachment tiers: {sorted(missing)}")
    if not rows:
        raise ValueError("no matching vehicle damage fragments")
    with archive.open("rb") as file:
        prepared = {r["name"]: compile_attachment(r, file) for r in rows}
    destination.mkdir()
    for name, (payload, _) in prepared.items():
        (destination / (name + ".zft")).write_bytes(payload)
    return {name: count for name, (_, count) in prepared.items()}
