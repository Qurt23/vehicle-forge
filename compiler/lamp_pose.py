"""Translate identified rigid lamp assemblies, preserving donor orientation."""
import struct
import numpy as np


def targets(placement, lamps, regions, mapping, overrides):
    # Detection already applies node hierarchy and vehicle orientation.
    found = {}
    owners = {}
    for key, lamp in lamps.items():
        node, primitive, _ = map(int, key.split(":"))
        joint = mapping.get((node, primitive), {}).get(regions[key][0])
        if not joint:
            continue
        name = joint.removesuffix("_glass")
        if name in found and joint != name:
            continue
        point = np.asarray(overrides.get(key, lamp["position"]), dtype=float)
        if point.shape != (3,) or not np.isfinite(point).all():
            raise ValueError(f"Invalid light XYZ for {key}")
        x, y, z, _ = placement @ np.r_[point, 1.]
        xyz = np.array([x, -z, y])
        if not np.isfinite(xyz).all():
            raise ValueError("Invalid fitted light position")
        if key in overrides:
            original = placement @ np.r_[lamp["position"], 1.]
            if np.linalg.norm(xyz - original[[0,2,1]]*[1,-1,1]) > .5:
                raise ValueError(f"Manual lamp offset exceeds 0.5 m from detected group {key}")
        if name in owners and joint == owners[name][1]:
            raise ValueError(f"Ambiguous lamp target for {joint}")
        owners[name] = (key, joint)
        found[name] = xyz
    unused = set(overrides) - {key for key, _ in owners.values()}
    if unused:
        print("Warning: no unique lamp anchor for manual XYZ:", ", ".join(sorted(unused)), flush=True)
    return found


def shared_beam_targets(positions, lamps, bones):
    """Use a unique combined optical assembly when there is no separate high beam."""
    from collections import Counter
    from vehicle_lighting import joint_name
    names = Counter(b["name"] for b in bones)
    candidates = Counter(joint_name(lamp) for lamp in lamps.values())
    result = dict(positions)
    for side in ("l", "r"):
        low, high = "headlight_"+side, "headlight_hi_"+side
        if (low in positions and high not in positions and names[high] == 1
                and candidates[low] == 1 and not candidates[high]):
            result[high] = positions[low].copy()
    return result


def translate(fragment, bones, positions):
    if not positions:
        return
    v, ptr = fragment.v, fragment.ptr
    sk = ptr(fragment.draw+24)
    descriptors, inverse, local = (ptr(sk+field) for field in (40,48,56))
    if len(bones) != struct.unpack_from("<H",v,sk+108)[0]:
        raise ValueError("Lamp skeleton count mismatch")
    world = ptr(ptr(160)+32) if struct.unpack_from("<Q",v,160)[0] else None
    pending = {}

    def shift(at, expected, delta):
        old = np.asarray(struct.unpack_from("<3f",v,at))
        if at in pending or not np.allclose(old,expected,rtol=0,atol=3e-6):
            raise ValueError("Incompatible lamp pose table")
        pending[at] = old+delta

    def matrix(bone):
        return np.asarray(bone["bind_matrix"]).reshape(4,4)

    offsets = {}
    for b in bones:
        i, parent, name = b["index"], b["parent"], b["name"]
        if name in positions:
            if parent is None or parent in offsets:
                raise ValueError("Unsupported lamp hierarchy")
            delta = positions[name] - np.asarray(b["pivot"])
            local_delta = delta @ np.linalg.inv(matrix(bones[parent])[:3,:3])
            shift(descriptors+80*i+16,b["translation"],local_delta)
            shift(local+64*i+48,b["translation"],local_delta)
        elif parent in offsets:
            if name != bones[parent]["name"]+"_glass":
                raise ValueError(f"Unexpected child of lamp joint: {name}")
            delta = offsets[parent]
        else:
            continue
        offsets[i] = delta
        inv = np.linalg.inv(matrix(b))
        shift(inverse+64*i+48,inv[3,:3],-delta @ inv[:3,:3])
        if world is not None:
            shift(world+48*i+16,b["pivot"],delta)
    if set(positions)-{bones[i]["name"] for i in offsets}:
        raise ValueError("Missing lamp joint")
    for at, xyz in pending.items():
        struct.pack_into("<3f",v,at,*xyz)
