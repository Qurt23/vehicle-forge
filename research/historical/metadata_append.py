"""Build the additive 1.0.2.1 metadata experiment only for the measured control."""
import hashlib
import struct
from metadata_control import hash32, system, u

BASE_SHA = "717a52e0b179bbf69d17e1f9d8a330000bc6868a20069e616e0f0629a556d83b"
NAME = "sdk_test_vehicle_001"

def build(original, model_name=None):
    if model_name is None:
        model_name = NAME
    if not (model_name.isascii() and model_name.isidentifier() and model_name == model_name.lower() and len(model_name) <= 63):
        raise ValueError("invalid model identifier")
    if hashlib.sha256(original).hexdigest() != BASE_SHA:
        raise ValueError("unrecognized metadata control")
    b = bytearray(original)
    directory = system(u("Q",b,56))
    count = u("H",b,76)
    desc = [struct.unpack_from("<IIQ",b,directory+16*i) for i in range(count)]
    def block(i):
        h,n,p = desc[i-1]
        return h,n,system(p)
    def require(ok):
        if not ok:
            raise ValueError("unexpected control layout")
    root_index = u("I",b,32)
    root = block(root_index)[2]
    items,capacity,ref = struct.unpack_from("<IIQ",b,root+40)
    require(items==capacity and ref==6 and block(6)[1]==items*8)
    # The single eight-byte gap before block 24 allows the pointer vector
    # to grow while every existing pool reference keeps its block and offset.
    _,n24,a24=block(24)
    _,nv,av=block(6)
    require(a24+n24==av and block(119)[2]+block(119)[1]==a24-8)
    require(b[a24-8:a24]==bytes(8))
    b[a24-8:av+nv-8]=original[a24:av+nv]
    desc[23]=(desc[23][0],n24,desc[23][2]-8)
    desc[5]=(desc[5][0],nv+8,desc[5][2]-8)
    model_type,nmodels,models=block(121)
    stride=nmodels//327
    donor=models+23*stride
    string_pool=block(10)[2]
    name_ref=u("Q",b,donor+8)
    require(name_ref&4095==10 and b[string_pool+(name_ref>>20):][:8]==b"banshee\0")
    # New immutable metadata instance. Share the donor's declared handling and
    # configuration references. None of the live CModelInfo objects are copied.
    model=bytearray(b[donor:donor+stride])
    new_model_idx=count+1
    new_string_idx=count+2
    struct.pack_into("<Q",model,8,new_string_idx)
    struct.pack_into("<I",model,176,hash32(model_name))
    start=len(b)-8192
    require(not any(b[start:]))
    name_at=start+stride
    name=model_name.encode("ascii")+bytes(1)
    directory_at=(name_at+len(name)+15)&~15
    require(directory_at+16*(count+2)<=len(b))
    b[start:start+stride]=model
    b[name_at:name_at+len(name)]=name
    desc.extend([(model_type,stride,0x50000000+start),(16,len(name),0x50000000+name_at)])
    for i,entry in enumerate(desc):
        struct.pack_into("<IIQ",b,directory_at+i*16,*entry)
    struct.pack_into("<Q",b,56,0x50000000+directory_at)
    struct.pack_into("<H",b,76,len(desc))
    struct.pack_into("<Q",b,av+nv-8,new_model_idx)
    struct.pack_into("<II",b,root+40,items+1,capacity+1)
    require(b[models:models+nmodels]==original[models:models+nmodels])
    require(b[av-8:av+nv-8]==original[av:av+nv])
    require(b[a24-8:av-8]==original[a24:av])
    return b

def pad_deflate(stream, size):
    # Insert legal, non-final empty RFC1951 blocks before the original first
    # block. The encoder's zlib header and Adler-32 remain valid.
    gap=size-len(stream)
    for six in range(5):
        rem=gap-6*six
        if rem>=0 and rem%5==0:
            return stream[:2]+b"\x00\x00\x00\xff\xff"*(rem//5)+b"\x02\x00\x00\x00\xff\xff"*six+stream[2:]
    raise ValueError("cannot fit encoded stream")

def main():
    import argparse
    import json
    import os
    from pathlib import Path
    import zlib
    import zopfli.zlib
    from metadata_control import ENTRY, STORED
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock", type=Path)
    parser.add_argument("private", type=Path)
    parser.add_argument("--prepared", type=Path, help="previously prepared compressed candidate")
    args = parser.parse_args()
    if args.private.samefile(args.stock) or args.private.stat().st_nlink != 1:
        raise ValueError("destination must be a private independent file")
    with args.stock.open("rb") as f:
        f.seek(ENTRY)
        control=f.read(STORED)
    body=zlib.decompress(control)
    candidate=bytes(build(body))
    packed=(args.prepared.read_bytes() if args.prepared else
            pad_deflate(zopfli.zlib.compress(candidate,numiterations=1), STORED))
    decoder=zlib.decompressobj()
    if len(packed)!=STORED or decoder.decompress(packed)!=candidate or not decoder.eof or decoder.unused_data:
        raise ValueError("candidate failed structural readback")
    # Only the stock and previously verified one-byte class control are valid inputs.
    with args.private.open("r+b") as f:
        f.seek(ENTRY)
        previous=f.read(STORED)
        previous_hash=hashlib.sha256(zlib.decompress(previous)).hexdigest()
        if previous_hash not in (BASE_SHA,"c79e9380a510327bf6868ba30b2ad118247c7b015803925ac6ea2f1c517843e7"):
            raise ValueError("unknown private archive state")
        try:
            f.seek(ENTRY)
            f.write(packed)
            f.flush()
            os.fsync(f.fileno())
            f.seek(ENTRY)
            if f.read(STORED)!=packed:
                raise IOError("disk readback failed")
        except Exception:
            f.seek(ENTRY)
            f.write(previous)
            f.flush()
            os.fsync(f.fileno())
            raise
    print(json.dumps({"model":NAME,"original_records":327,"additional_metadata_records":1,
                      "body_sha256":hashlib.sha256(candidate).hexdigest(),
                      "compressed_size":len(packed),"native_result":"pending"}))

if __name__=="__main__":
    main()
