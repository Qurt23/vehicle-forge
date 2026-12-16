"""Private late-dispatch test inputs for the verified 1.0.2.1 PSO schemas."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import zlib
from metadata_control import ENTRY, STORED, MODEL, hash32, system, u
from metadata_append import BASE_SHA, pad_deflate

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

