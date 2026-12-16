"""Prepare private paired fragment-name trials for build 1.0.2.1."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import tempfile

from fragment_names import (drawable_name_field, name_fields, name_pointer,
                            write_drawable_name, write_fragment_name)
from resource_packer import ResourcePacker

# The control and experimental files have identical section sizes and pointer
# targets. Only the bytes in the reserved name string differ within each pair.
TIERS = ("", "_hi", "_mid")


def block_count(size):
    """Full 64 KiB pages form one span, followed by any residual bytes."""
    return int(size >= 65536) + int(bool(size % 65536))


def compare_pair(source, original, replacement):
    if len(source) < 16:
        raise ValueError("truncated stored fragment header")
    magic, version, flags, vdesc, pdesc = struct.unpack_from("<4sB3sII", source)
    if (magic, version, flags) != (b"RSC8", 0x62, b"\x1f\0\0"):
        raise ValueError("unsupported stored fragment header")
    vlen, plen = vdesc & ~15, pdesc & ~15
    if ResourcePacker.stored_vehicle_fragment(source[16:16+vlen], source[16+vlen:]) != source:
        raise ValueError("invalid input section descriptors")
    system, graphics = source[16:16+vlen], source[16+vlen:]
    map_offset = name_pointer(system, 8)
    counts = tuple(system[map_offset+8:map_offset+10])
    reserve = (max(len(original), len(replacement)) + 16) & ~15
    drawable_reserve = (max(len(original), len(replacement)) + 20) & ~15
    new_length = vlen + reserve + drawable_reserve
    if counts != (block_count(vlen), block_count(plen)) or block_count(new_length) != counts[0]:
        raise ValueError("extension would require a different block map")
    extended = system + bytes(reserve + drawable_reserve)
    converted = []
    for frag, drawable in ((original,original),(replacement,original),(replacement,replacement)):
        out = write_fragment_name(extended, original, frag, string_offset=vlen, reserved_size=reserve)
        out = write_drawable_name(out, original, drawable,
                                  string_offset=vlen+reserve, reserved_size=drawable_reserve)
        if name_fields(out)[0] != frag or drawable_name_field(out)[0] != drawable:
            raise ValueError("name readback failed")
        converted.append(ResourcePacker.stored_vehicle_fragment(out,graphics))
    ranges = [(16+vlen,16+vlen+reserve),(16+vlen+reserve,16+new_length)]
    for left,right,(start,stop) in zip(converted,converted[1:],ranges):
        if left[:start]!=right[:start] or left[stop:]!=right[stop:]:
            raise ValueError("paired files differ outside the name slot")
    metadata = dict(original=original,replacement=replacement,
                    containerNameRanges=ranges,blockCounts=counts,drawablePointerField=drawable_name_field(system)[1],
                    virtualDescriptor=new_length|6,physicalDescriptor=pdesc,
                    physicalSha256=hashlib.sha256(graphics).hexdigest(),
                    sourceSha256=hashlib.sha256(source).hexdigest(),
                    sha256=[hashlib.sha256(blob).hexdigest() for blob in converted])
    return converted,metadata
