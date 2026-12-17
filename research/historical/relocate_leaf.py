"""Move one primitive data block within its original resource page."""
import hashlib
import struct
from late_vehicle_package import directory
from metadata_control import system, u
from verify_extended_package import decode_packages


def verified_leaf(stock):
    if hashlib.sha256(stock).hexdigest() != "1970d79241e6d528776d5c84b0a95a4d0c08be5c46143f958a2a3a46fd783718":
        raise ValueError("unrecognized stock package")
    blocks = directory(stock)
    kind,length,pointer = blocks[0]
    start = system(pointer)
    end = start+length
    if (kind,start,length)!=(1,65264,256) or any(stock[end:end+16]):
        raise ValueError("unexpected primitive block layout")
    body = bytearray(stock)
    body[start:start+16] = bytes(16)
    body[start+16:end+16] = stock[start:end]
    table = system(u("Q",stock,56))
    struct.pack_into("<Q",body,table+8,pointer+16)
    original,relocated = decode_packages((stock,bytes(body)))
    if any(original[k]!=relocated[k] for k in ("roots","instances","schema")):
        raise ValueError("independent decode changed after relocation")
    return bytes(body)

if __name__=="__main__":
    from stock_loose_package import run
    run(mapped=True,transfers=True,leaf_control=True)
