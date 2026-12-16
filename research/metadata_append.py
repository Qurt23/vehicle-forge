"""Build the additive 1.0.2.1 metadata experiment only for the measured control."""
import hashlib
import struct
from metadata_control import hash32, system, u

BASE_SHA = "717a52e0b179bbf69d17e1f9d8a330000bc6868a20069e616e0f0629a556d83b"
NAME = "sdk_test_vehicle_001"

def pad_deflate(stream, size):
    # Insert legal, non-final empty RFC1951 blocks before the original first
    # block. The encoder's zlib header and Adler-32 remain valid.
    gap=size-len(stream)
    for six in range(5):
        rem=gap-6*six
        if rem>=0 and rem%5==0:
            return stream[:2]+b"\x00\x00\x00\xff\xff"*(rem//5)+b"\x02\x00\x00\x00\xff\xff"*six+stream[2:]
    raise ValueError("cannot fit encoded stream")

