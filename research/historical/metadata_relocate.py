"""Positive block-traversal control for the exact stock merged metadata."""
import hashlib
import struct
from metadata_append import BASE_SHA
from metadata_control import model_fields, system, u


def relocate_banshee(stock):
    if hashlib.sha256(stock).hexdigest() != BASE_SHA:
        raise ValueError("unexpected source metadata")
    data = bytearray(stock)
    directory = system(u("Q", stock, 56))
    count = u("H", stock, 76)
    entries = list(struct.iter_unpack("<IIQ", stock[directory:directory + 16 * count]))
    kind, length, base = entries[120]
    start = system(base)
    stride = length // 327
    donor = 23 * stride
    last = length - stride
    class_at, = model_fields(stock)
    assert start + donor <= class_at < start + donor + stride
    extra = len(stock) - 8192
    new_directory = extra + stride
    assert not any(stock[extra:]) and new_directory + 16 * (count + 1) <= len(stock)
    data[extra:extra + stride] = stock[start + donor:start + donor + stride]
    data[extra + class_at - start - donor] = 4
    data[start + donor:start + donor + stride] = stock[start + last:start + length]
    data[start + last:start + length] = bytes(stride)
    entries[120] = kind, last, base
    entries.append((kind, stride, 0x50000000 + extra))
    _, size, pointer = entries[5]
    refs = range(system(pointer), system(pointer) + size, 8)
    for old_offset, new_ref in [(donor, count + 1), (last, (donor << 20) | 121)]:
        location, = [p for p in refs if u("Q", stock, p) == ((old_offset << 20) | 121)]
        struct.pack_into("<Q", data, location, new_ref)
    for i, record in enumerate(entries):
        struct.pack_into("<IIQ", data, new_directory + 16 * i, *record)
    struct.pack_into("<Q", data, 56, 0x50000000 + new_directory)
    struct.pack_into("<H", data, 76, len(entries))
    return data

def append_in_original(stock, model_name=None):
    """Grow block 121 in place within the stock resource allocation."""
    from metadata_append import build
    data = build(stock, model_name)
    directory = system(u("Q", data, 56))
    entries = list(struct.iter_unpack("<IIQ", data[directory:directory + 16 * u("H", data, 76)]))
    kind, length, base = entries[120]
    _, stride, temporary = entries[-2]
    donor = bytes(data[system(temporary):system(temporary) + stride])
    end = system(base) + length
    following = sorted((system(p), n, i) for i, (_, n, p) in enumerate(entries[:-2]) if system(p) >= end)
    # Free one whole subsequent block, then slide its predecessors to make
    # room. PSO object references encode block indices and relative offsets.
    scratch = (directory + 16 * len(entries) + 15) & ~15
    affected = []
    cursor = end
    for start, n, index in following:
        if start - cursor >= 16 or any(data[cursor:start]):
            raise ValueError("unaccounted data between pool blocks")
        affected.append((start, n, index))
        cursor = start + n
        if stride <= n <= len(data) - scratch:
            break
    else:
        raise ValueError("no movable pool fits verified scratch region")
    if any(data[scratch:scratch + n]):
        raise ValueError("scratch space occupied")
    def move(start, n, index, target):
        h, _, _ = entries[index]
        data[target:target + n] = stock[start:start + n]
        entries[index] = h, n, 0x50000000 + target
    move(*affected.pop(), scratch)
    for start, n, index in reversed(affected):
        move(start, n, index, start + stride)
    data[end:end + stride] = donor
    entries[120] = kind, length + stride, base
    # Drop temporary model block. The following string block takes its ID.
    del entries[-2]
    struct.pack_into("<Q", data, end + 8, len(entries))
    _, n, p = entries[5]
    struct.pack_into("<Q", data, system(p) + n - 8, (length << 20) | 121)
    struct.pack_into("<H", data, 76, len(entries))
    for i, record in enumerate(entries):
        struct.pack_into("<IIQ", data, directory + 16 * i, *record)
    return data
