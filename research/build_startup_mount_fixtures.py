import struct,hashlib

def framed(body):
    frame = len(body) - 20
    if body[frame:frame+8] != b"CHKS\0\0\0\x14" or body[-4:] != b"zppp":
        raise ValueError("unsupported checksum frame")
    struct.pack_into(">II", body, frame + 8, 0, 0)
    h = 0x3fac7125
    for byte in body:
        h = ((h + (byte if byte < 128 else byte - 256)) * 0x401) & 0xffffffff
        h ^= h >> 6
    h = h * 9 & 0xffffffff
    struct.pack_into(">II", body, frame + 8, len(body), (h ^ (h >> 11)) * 0x8001 & 0xffffffff)
    return bytes(body)


