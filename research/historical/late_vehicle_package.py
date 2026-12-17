"""Private late-dispatch test inputs for the verified 1.0.2.1 PSO schemas."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import zlib
from metadata_control import ENTRY, STORED, MODEL, hash32, system, u
from metadata_append import BASE_SHA, pad_deflate

NAME = "sdk_test_vehicle_001"
PACKAGE = "sdk_vehicle_package"
DONOR = 0x9607010
DONOR_STORED = 25050

def directory(body):
    if len(body) < 80:
        raise ValueError("truncated metadata header")
    start = system(u("Q", body, 56))
    count = u("H", body, 76)
    if count > 4095 or start + count * 16 > len(body):
        raise ValueError("block directory exceeds resource")
    blocks = list(struct.iter_unpack("<IIQ", body[start:start+16*count]))
    for kind, size, pointer in blocks:
        if system(pointer) + size > len(body):
            raise ValueError("block exceeds resource")
    return blocks


def address(ref, blocks, required):
    index = (ref & 4095) - 1
    if not 0 <= index < len(blocks):
        raise ValueError("invalid block")
    kind, length, pointer = blocks[index]
    offset = ref >> 20
    if required < 0 or offset + required > length:
        raise ValueError("invalid extent")
    return kind, system(pointer) + offset


def string_bytes(body, blocks, ref):
    kind, start = address(ref, blocks, 1)
    if kind != 16:
        raise ValueError("invalid string block type")
    _, length, pointer = blocks[(ref & 4095) - 1]
    end = body.find(bytes(1), start, system(pointer) + length)
    if end < 0:
        raise ValueError("unterminated string in metadata block")
    return body[start:end]


def model(body,blocks,name):
    matches=[]
    for i,(kind,n,ptr) in enumerate(blocks):
        if kind!=MODEL:continue
        if n%1152:raise ValueError("invalid model block")
        for off in range(0,n,1152):
            at=system(ptr)+off
            if string_bytes(body, blocks, u("Q",body,at+8)).decode("ascii")==name:
                matches.append((at,(off<<20)|(i+1)))
    row,=matches
    return row

def relocate_directory(body,blocks,start):
    at=(start+15)&~15
    end=at+16*len(blocks)
    if end>len(body) or any(body[at:end]):
        raise ValueError("directory destination unavailable")
    for i,rec in enumerate(blocks):
        struct.pack_into("<IIQ",body,at+16*i,*rec)
    struct.pack_into("<Q",body,56,0x50000000+at)
    struct.pack_into("<H",body,76,len(blocks))

def standalone(original):
    body=bytearray(original)
    blocks=directory(body)
    row,ref=model(body,blocks,"banshee")
    kind,root=address(u("I",body,32),blocks,184)
    if kind!=0xd25ffb01 or u("Q",body,root+56):raise ValueError("unexpected root")
    capacity,count,vector=struct.unpack_from("<IIQ",body,root+40)
    kind,array=address(vector,blocks,count*8)
    if kind!=7 or capacity!=count or sum(u("Q",body,array+8*i)==ref for i in range(count))!=1:
        raise ValueError("donor record missing from root")
    at=len(body)-2048
    if any(body[at:]): raise ValueError("private scratch tail unavailable")
    name=NAME.encode("ascii")+bytes(1)
    body[at:at+len(name)]=name
    blocks.append((16,len(name),0x50000000+at))
    struct.pack_into("<Q",body,row+8,len(blocks))
    struct.pack_into("<I",body,row+176,hash32(NAME))
    struct.pack_into("<Q",body,array,ref)
    struct.pack_into("<II",body,root+40,1,1)
    relocate_directory(body,blocks,at+len(name))
    model(body,directory(body),NAME)
    return bytes(body)

def add_dependency(original, first=False):
    if hashlib.sha256(original).hexdigest()!=BASE_SHA: raise ValueError("not stock metadata")
    body=bytearray(original)
    blocks=directory(body);row,_=model(body,blocks,"phoenix")
    cap,n,ref=struct.unpack_from("<IIQ",body,row+64)
    k,a=address(ref,blocks,n*4)
    keys=list(struct.unpack_from("<III",body,a))
    if cap!=3 or n!=3 or keys!=[hash32("phoenix/"+s) for s in ("vehicleinfostr","hullinfo","handlinginfo")]:
        raise ValueError("unexpected stock package dependencies")
    at=len(body)-8192
    if any(body[at:]):raise ValueError("no scratch space")
    keys.insert(0 if first else len(keys), hash32(PACKAGE))
    struct.pack_into("<IIII",body,at,*keys)
    blocks.append((k,16,0x50000000+at))
    struct.pack_into("<IIQ",body,row+64,4,4,len(blocks))
    relocate_directory(body,blocks,at+16)
    return bytes(body)

def prepare(archive,out,first=False):
    out.mkdir(exist_ok=False)
    with archive.open("rb") as f:
        f.seek(DONOR);donor=zlib.decompress(f.read(DONOR_STORED))
        f.seek(ENTRY);stock=zlib.decompress(f.read(STORED))
    single=standalone(donor);trigger=add_dependency(stock,first)
    (out/"single-record.bin").write_bytes(single)
    import imagecodecs
    packed=bytes(imagecodecs.deflate_encode(trigger,level=12))
    if len(packed)>STORED:
        import zopfli.zlib
        packed=zopfli.zlib.compress(trigger,numiterations=1)
    packed=pad_deflate(packed,STORED)
    if zlib.decompress(packed)!=trigger:raise ValueError("bad compressed readback")
    (out/"trigger.zlib").write_bytes(packed)
    print(json.dumps(dict(package=PACKAGE,packageHash=hex(hash32(PACKAGE)),newName=NAME,
                          singleRecordBytes=len(single),triggerBytes=len(packed))))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("archive",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args();prepare(a.archive,a.out)
