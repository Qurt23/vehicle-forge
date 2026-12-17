"""Build a private startup definition and its separately named vehicle-info resource."""

from local_paths import BIN, EVIDENCE, GAME, PRIVATE, isolated_archive, require_isolated
import hashlib
import json
from pathlib import Path
import struct
import uuid
import zlib

from late_vehicle_package import BASE_SHA, ENTRY, NAME, STORED, address, directory, hash32, model, system, u
from metadata_relocate import append_in_original
from stock_loose_package import phoenix_body


def build(stock):
    if hashlib.sha256(stock).hexdigest()!=BASE_SHA:
        raise ValueError("unrecognized stock table")
    body=bytearray(append_in_original(stock))
    blocks=directory(body)
    original,_=model(body,blocks,"phoenix")
    custom,_=model(body,blocks,NAME)
    definition=bytearray(body[original:original+1152])
    struct.pack_into("<Q",definition,8,u("Q",body,custom+8))
    struct.pack_into("<I",definition,176,hash32(NAME))
    # Retain relative offsets and capacity within each shared hash-array block.
    arrays={}
    for field in (72,88,104,136):
        capacity,count,ref=struct.unpack_from("<IIQ",definition,field-8)
        if not ref and not capacity and not count:continue
        kind,_=address(ref,blocks,capacity*4)
        if kind!=0x4a or count>capacity or ref&0xff000:
            raise ValueError("unexpected source vector")
        arrays.setdefault(ref&4095,[]).append((field,ref>>20,capacity*4))
    # append_in_original placed one moved pool block in the originally
    # verified scratch tail. Reuse its free suffix and spare directory slot.
    if len(arrays)!=1 or any(stock[-8192:]):
        raise ValueError("unexpected scratch layout")
    ptr_at=system(u("Q",body,56))
    next_pool=min(system(ptr) for _,_,ptr in blocks if system(ptr)>ptr_at)
    if ptr_at<len(stock)-8192 or ptr_at+16*(len(blocks)+1)>next_pool:
        raise ValueError("no spare directory entry")
    cursor=(max(system(ptr)+size for _,size,ptr in blocks)+15)&~15
    def append(blob):
        if cursor<len(stock)-8192 or cursor+len(blob)>len(body) or any(body[cursor:cursor+len(blob)]):
            raise ValueError("no verified free payload extent")
        body[cursor:cursor+len(blob)]=blob
        return 0x50000000+cursor
    for block,entries in arrays.items():
        first=min(off for _,off,_ in entries)
        end=max(off+length for _,off,length in entries)
        _,at=address(block | first<<20,blocks,end-first)
        payload=bytearray(body[at:at+end-first])
        for field,off,length in entries:
            if field==72:
                expected=tuple(hash32("phoenix/"+key) for key in ("vehicleinfostr","hullinfo","handlinginfo"))
                if length!=12 or struct.unpack_from("<III",payload,off-first)!=expected:
                    raise ValueError("unexpected Phoenix package dependencies")
                struct.pack_into("<I",payload,off-first,hash32(NAME+"/vehicleinfostr"))
        blocks.append((0x4a,len(payload),append(payload)))
        if len(blocks)>4095:raise ValueError("block directory full")
        for field,off,_ in entries:
            struct.pack_into("<Q",definition,field,(off-first)<<20 | len(blocks))
    body[custom:custom+1152]=definition
    struct.pack_into("<IIQ",body,ptr_at+16*(len(blocks)-1),*blocks[-1])
    struct.pack_into("<H",body,76,len(blocks))
    return bytes(body)


if __name__=="__main__":
    with (GAME/"packs.rpf").open("rb") as f:
        f.seek(ENTRY)
        stock=zlib.decompress(f.read(STORED))
    body=build(stock)
    package,archive_id=phoenix_body()
    work=PRIVATE/("owned-vehicle-info-"+uuid.uuid4().hex)
    (work/NAME).mkdir(parents=True)
    (work/"startup.bin").write_bytes(body)
    (work/NAME/"vehicleinfostr.zmt").write_bytes(struct.pack("<4s4BII",b"RSC8",3,31,0,0,len(package),3)+package)
    blocks=directory(body)
    original_blocks=directory(stock)
    baseline=json.loads((EVIDENCE/"registry-stock-world.json").read_bytes())
    # Check every original definition's bytes even when block positions moved.
    def records(data,table):
        from late_vehicle_package import MODEL,string_bytes
        out={}
        for kind,n,p in table:
            if kind!=MODEL:continue
            for pos in range(system(p),system(p)+n,1152):
                key=string_bytes(data,table,u("Q",data,pos+8))
                if key in out:raise ValueError("duplicate model")
                out[key]=data[pos:pos+1152]
        return out
    a,b=records(stock,original_blocks),records(body,blocks)
    if len(a)!=len(baseline["vehicles"]) or set(b)-set(a)!={NAME.encode()} or any(b[k]!=v for k,v in a.items()):
        raise ValueError("original model definitions changed")
    result=dict(privateDirectory=str(work),originalDefinitionsByteIdentical=len(a),startupDefinitions=len(b),
                vehicleInfoKey=f"{hash32(NAME+'/vehicleinfostr'):08x}",vehicleInfoSource=archive_id,
                startupBytes=len(body),archiveInstalled=False,nativeRegistrationVerified=False)
    (EVIDENCE/"owned-vehicle-info-readback.json").write_text(json.dumps(result,indent=2))
    print(result)
from contextlib import contextmanager
import os



def prepare_reference_fragments():
    """Own the three discovery-time payloads until the isolated run finishes staging."""
    root = PRIVATE / "name-trials-v2" / "medium_drawable"
    rows = json.loads((EVIDENCE/"fragment-name-matrix-readback.json").read_bytes())
    rows = [row for row in rows if row["set"] == "medium_drawable"]
    names = {NAME + suffix + ".zft" for suffix in ("", "_hi", "_mid")}
    if len(rows) != len(names) or {row["filename"] for row in rows} != names:
        raise ValueError("incomplete or duplicate reference fragment descriptors")
    payloads = {}
    for row in rows:
        filename = row["filename"]
        payload = (root / filename).read_bytes()
        if len(payload) != row["bytes"] or payload[:4] != b"RSC8":
            raise ValueError(f"reference fragment does not match readback: {filename}")
        payloads[filename] = payload
    return payloads


@contextmanager
def stage():
    require_isolated()
    _, archive = isolated_archive()
    stream=BIN/"mods/stream"
    manifest=json.loads((EVIDENCE/"owned-vehicle-info-readback.json").read_bytes())
    work=Path(manifest["privateDirectory"]).resolve()
    if (archive.resolve()!=archive or archive.stat().st_nlink!=1 or any(stream.iterdir())
            or not work.is_relative_to(PRIVATE.resolve())):
        raise ValueError("isolated archive, inputs or mounts unavailable")
    with archive.open("rb") as file:
        file.seek(ENTRY)
        original=file.read(STORED)
    stock=zlib.decompress(original)
    expected=build(stock)
    packed=(work/"startup.zlib").read_bytes()
    if len(packed)!=STORED or zlib.decompress(packed)!=expected:
        raise ValueError("encoded archive candidate mismatch")
    sources = prepare_reference_fragments()
    sources[NAME + "/vehicleinfostr.zmt"] = (work / NAME / "vehicleinfostr.zmt").read_bytes()
    staged=[]
    directory=stream/NAME
    modified=False
    def write_member(data):
        with archive.open("r+b") as file:
            file.seek(ENTRY)
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
            file.seek(ENTRY)
            if file.read(STORED)!=data:raise IOError("archive write verification failed")
    try:
        (work/"original-member.zlib").write_bytes(original)
        directory.mkdir()
        for relative,payload in sources.items():
            dest=stream/relative
            with dest.open("xb") as file:
                staged.append(dest)
                file.write(payload)
        modified=True
        write_member(packed)
        yield
    finally:
        if modified:write_member(original)
        for dest in staged:dest.unlink(missing_ok=True)
        if directory.is_dir():directory.rmdir()
