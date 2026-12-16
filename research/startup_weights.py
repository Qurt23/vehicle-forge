"""Repack only immutable weighted-choice arrays in the pinned 1.0.2.1 schema."""
import struct

def compact(table,data,additions,extra):
    if [i for i,(tag,_,_) in enumerate(table,1) if tag==0x3aace08d]!=[103,104]:
        raise ValueError("unknown weight consumers")
    original=data(79)
    if table[78][0]!=0x6442e507:raise ValueError("unknown weight pool")
    groups={i:bytearray(data(i)) for i in (103,104)}
    lookup={}
    packed=bytearray()
    occupied=[]
    def visit(buf,stock=False):
        if len(buf)%64:raise ValueError("truncated weight groups")
        for j in range(0,len(buf),64):
            size,n,ref=struct.unpack_from("<IIQ",buf,j+8)
            if not ref and not n and not size:continue
            if ref&0xfffff!=79 or n>size:raise ValueError("unexpected weight reference")
            off=ref>>20
            if stock:occupied.append((off,size*8))
            if off>=len(original):continue
            payload=original[off:off+size*8]
            if len(payload)!=size*8:raise ValueError("invalid weight extent")
            if payload not in lookup:
                lookup[payload]=len(packed)
                packed.extend(payload)
    for buf in groups.values():visit(buf,True)
    cursor=0
    for start,length in sorted(occupied):
        if cursor!=start:raise ValueError("weight coverage mismatch")
        cursor+=length
    if cursor!=len(original):raise ValueError("unreferenced weights")
    buffers=[*groups.values(),additions.get(104,b""),*(buf for tag,buf in extra if tag==0x3aace08d)]
    for buf in buffers[2:]:visit(buf)
    full=original+additions.get(79,b"")
    dest=packed+additions.get(79,b"")
    for buf in buffers:
        for j in range(0,len(buf),64):
            size,n,ref=struct.unpack_from("<IIQ",buf,j+8)
            if not ref:continue
            off=ref>>20
            payload=full[off:off+size*8]
            target=lookup[bytes(payload)] if off<len(original) else off-len(original)+len(packed)
            if len(payload)!=size*8 or dest[target:target+len(payload)]!=payload:
                raise ValueError("changed weighted component choice")
            struct.pack_into("<Q",buf,j+16,(target<<20)|79)
    groups[79]=packed
    return groups
