"""Stock-only controls for physical relocation with stable logical block IDs."""
import hashlib
import struct
from late_vehicle_package import directory
from metadata_control import system,u
from verify_extended_package import decode_packages


def relocate(stock, stage):
    if hashlib.sha256(stock).hexdigest() != "1970d79241e6d528776d5c84b0a95a4d0c08be5c46143f958a2a3a46fd783718":
        raise ValueError("unknown control")
    blocks = directory(stock)
    body = bytearray(stock)
    table = system(u("Q",stock,56))
    def put(i,start):
        _,length,ptr = blocks[i-1]
        old = system(ptr)
        if start%16 or start+length>len(stock):
            raise ValueError("invalid physical placement")
        body[start:start+length] = stock[old:old+length]
        struct.pack_into("<Q",body,table+16*(i-1)+8,0x50000000+start)
    def reorder(ids,order):
        if sorted(ids)!=sorted(order):
            raise ValueError("invalid permutation")
        start = system(blocks[ids[0]-1][2])
        end = start
        for i in ids:
            _,size,ptr = blocks[i-1]
            if system(ptr)!=end: raise ValueError("noncontiguous blocks")
            end += (size+15)&~15
        body[start:end] = bytes(end-start)
        for i in order:
            put(i,start)
            start += (blocks[i-1][1]+15)&~15
    if stage=="nested":
        reorder([10,2],[2,10])
    elif stage=="graph":
        # Swap equal-sized primitive pools, then move the other pools and
        # records in their original pages. The root pointer array stays put.
        put(12,system(blocks[6][2]))
        put(7,system(blocks[11][2]))
        reorder([14,6,4,11,8],[6,4,11,8,14])
        reorder([3,9,10,2],[10,2,3,9])
        put(1,system(blocks[0][2])+16)
        body[65264:65280]=bytes(16)
    elif stage=="root":
        reorder([5,1],[1,5])
    else:
        raise ValueError("unknown relocation stage")
    candidate=bytes(body)
    before,after=decode_packages((stock,candidate))
    if any(before[k]!=after[k] for k in ("roots","instances","schema")):
        raise ValueError("independent content comparison failed")
    return candidate
