"""Remove native plate attachment lookup keys from independent fragments.

The 1.0.2.1 skeleton lookup uses a power-of-two table of (key, index)
pairs, with linear probing and 0xffffffff as the empty key. Keep physical
joint indices, bind matrices and fragment groups intact.
"""
import struct
from vehicle_skeleton import bone_name_hash, joint_tag


PLATE_JOINTS = frozenset(("plate_f", "plate_r", "platelight", "platelight_glass"))
EMPTY = 0xffffffff


def lookup(rows, key):
    mask = len(rows) - 1
    at = key & mask
    for _ in rows:
        candidate, joint = rows[at]
        if candidate == EMPTY:
            return None
        if candidate == key:
            return joint
        at = (at + 1) & mask
    raise ValueError("Full native skeleton lookup table")


def without_keys(rows, removed):
    if not rows or len(rows) & (len(rows) - 1):
        raise ValueError("Invalid native skeleton lookup capacity")
    entries = [(key, index) for key, index in rows if key != EMPTY]
    if len(dict(entries)) != len(entries) or len(entries) >= len(rows):
        raise ValueError("Invalid native skeleton lookup entries")
    if any(lookup(rows, key) != index for key, index in entries):
        raise ValueError("Unreachable native skeleton lookup entries")
    result = [(EMPTY, 0)] * len(rows)
    mask = len(rows) - 1
    for key, index in entries:
        if key in removed:
            continue
        at = key & mask
        while result[at][0] != EMPTY:
            at = (at + 1) & mask
        result[at] = (key, index)
    return result


def suppress(fragment, bones):
    """Hide donor attachment lookups while preserving all imported geometry."""
    v = fragment.v
    skeleton = fragment.ptr(fragment.draw + 24)
    capacity, count = struct.unpack_from("<II", v, skeleton + 24)
    table = fragment.ptr(skeleton + 32)
    descriptors = fragment.ptr(skeleton + 40)
    if not 0 < count < capacity or capacity > 65536 or table + capacity * 8 > len(v):
        raise ValueError("Invalid native skeleton lookup extent")
    rows = list(struct.iter_unpack("<II", v[table:table + capacity * 8]))
    if sum(key != EMPTY for key, _ in rows) != count:
        raise ValueError("Invalid native skeleton lookup count")
    removed = set()
    for bone in bones:
        name, index = bone["name"], bone["index"]
        if name not in PLATE_JOINTS:
            continue
        desc = descriptors + 80 * index
        name_hash = struct.unpack_from("<I", v, desc + 28)[0]
        tag = struct.unpack_from("<H", v, desc + 74)[0]
        if name_hash != bone_name_hash(name.encode("ascii")) or tag != joint_tag(name):
            raise ValueError("Unexpected native plate joint identity")
        for key in (name_hash, tag):
            if lookup(rows, key) != index:
                raise ValueError("Unexpected native plate lookup owner")
            removed.add(key)
    if not removed:
        return 0
    result = without_keys(rows, removed)
    v[table:table + capacity * 8] = b"".join(struct.pack("<II", *row) for row in result)
    struct.pack_into("<I", v, skeleton + 28, count - len(removed))
    return len(removed)
