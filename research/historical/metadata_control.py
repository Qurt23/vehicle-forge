"""Private 1.0.2.1 type-0x7a control experiment. No archive bytes in this repo."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import zlib
import imagecodecs

ENTRY = 0xA934010
STORED = 9105758
PLAIN = 26083328
MODEL = 0xe59aa857

def u(fmt, data, at):
    return struct.unpack_from("<"+fmt, data, at)[0]

def system(ptr):
    if ptr >> 28 != 5:
        raise ValueError("unexpected section")
    return ptr & 0x0fffffff

def hash32(s):
    v = 0
    for byte in s.encode("ascii"):
        v = (v+byte) & 0xffffffff
        v = (v+(v<<10)) & 0xffffffff
        v ^= v>>6
    v = (v+(v<<3)) & 0xffffffff
    v ^= v>>11
    return (v+(v<<15)) & 0xffffffff

def model_fields(body):
    if body[16:21] != b"0DRPz":
        raise ValueError("metadata identity mismatch")
    schema = system(u("Q",body,40))
    directory = system(u("Q",body,56))
    blocks = [struct.unpack_from("<IIQ",body,directory+16*i) for i in range(u("H",body,76))]
    table, = [(system(ptr),size) for h,size,ptr in blocks if h==MODEL]
    desc, = [schema+32*i for i in range(u("H",body,72)) if u("I",body,schema+32*i)==MODEL]
    stride = u("I",body,desc+24)
    members = system(u("Q",body,desc+16))
    fields = dict(struct.unpack_from("<II",body,members+i*16) for i in range(u("H",body,desc+30)))
    if table[1] != 327*stride:
        raise ValueError("unexpected model table shape")
    for i in range(327):
        row = table[0]+i*stride
        ref = u("Q",body,row+fields[0x0b939623])
        block,size,ptr = blocks[(ref & 4095)-1]
        delta = ref>>20
        if block != 16 or delta >= size:
            raise ValueError("bad model name reference")
        start = system(ptr)+delta
        name = body[start:body.index(0,start,system(ptr)+size)].decode("ascii")
        if name == "banshee":
            yield row+fields[hash32("vehicleClass")]

def experiment(stock, dest, mode, value):
    if dest.samefile(stock) or dest.stat().st_nlink != 1:
        raise ValueError("requires independent private archive copy")
    with stock.open("rb") as f:
        f.seek(ENTRY)
        original = f.read(STORED)
    body = bytearray(zlib.decompress(original))
    if len(body)!=PLAIN or bytes(imagecodecs.deflate_encode(body,level=12))!=original:
        raise ValueError("original compressed stream cannot be reproduced")
    address, = model_fields(body)
    if body[address]!=6:
        raise ValueError("control does not match expected Banshee class")
    if mode=="class":
        body[address]=value
    output = bytes(imagecodecs.deflate_encode(body,level=12))
    if len(output)>STORED or zlib.decompress(output)!=body:
        raise ValueError(f"unusable compressed size {len(output)}")
    output=output.ljust(STORED,b"\0")
    with dest.open("r+b") as f:
        f.seek(ENTRY)
        if f.read(STORED)!=original:
            raise ValueError("destination control already modified")
        f.seek(ENTRY)
        f.write(output)
        f.flush()
        os.fsync(f.fileno())
        f.seek(ENTRY)
        if zlib.decompress(f.read(STORED))!=body:
            raise IOError("private archive readback mismatch")
    print(json.dumps(dict(mode=mode, compressed_identical=output==original,
                          field_offset=address,class_value=body[address],
                          payload_sha256=hashlib.sha256(body).hexdigest())))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("stock",type=Path)
    p.add_argument("private",type=Path)
    p.add_argument("mode",choices=("roundtrip","class"))
    p.add_argument("--value",type=int,choices=range(30),default=7)
    a=p.parse_args()
    experiment(a.stock,a.private,a.mode,a.value)
