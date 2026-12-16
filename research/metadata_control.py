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

