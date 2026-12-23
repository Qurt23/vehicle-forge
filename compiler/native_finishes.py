"""Source-driven opaque finish selection for the native rigid vehicle layout.

The separately instanced wheel shader cannot be spliced into a skinned
drawable. Its two sets of surface inputs also occur on the native rigid
vehicle permutations. Check their layout, then drive both layers from the
same source UVs and maps. No stock texture payloads are copied.
"""
from functools import lru_cache

LAYERS = {"4aa38282", "476ac73a"}
COLOUR = {"346394ea", "7d4f12e2"}
SPECULAR = {"4d56d7fe", "2bb2ede8"}
NORMAL = {"84c69350", "58b6e707"}
AUX = {"7485dafb", "cc155f4b"}
# Rigid vehicle part and secondary masks. The two stock Base wheel
# assemblies agree on both words for all 352 part-239 samples each.
# Part 65 is the existing automotive.relative_parts gloss-black selector.
MASKS = {
    "rim": (bytes.fromhex("4b0000ef"), bytes.fromhex("9880803f")),
    "gloss": (bytes.fromhex("ed000041"), bytes.fromhex("4080ff3f")),
}


def classify_finishes(appearance, root):
    """Only opt in for a proven black substrate with authored surface response.

    Keep albedo detail, authored zero reflectance, matte geometry, cut-outs,
    body paint, lighting, glass, user edits and unrelated glTF inputs separate.
    Never classify an unresolved albedo as black.
    """
    from PIL import Image

    @lru_cache(maxsize=None)
    def ranges(index):
        image = appearance["textures"][index]["source"]
        with Image.open(root/appearance["images"][image]["path"]) as im:
            return im.convert("RGBA").getextrema()

    for m, row in zip(appearance["materials"], appearance["automotive"], strict=True):
        s = m.get("_gtaSurface", {})
        pbr = m.get("pbrMetallicRoughness", {})
        diffuse = pbr.get("baseColorTexture")
        if (row["shader"] != "412da645" or not diffuse or m.get("alphaMode","OPAQUE") != "OPAQUE"
                or s.get("reflection", 0) <= 0 or s.get("intensity", 1) == 0
                or s.get("fresnel", 1) == 0 or m.get("emissiveTexture") or m.get("extensions")
                or pbr.get("metallicRoughnessTexture") or row.get("sourcePaint")
                or "explicit role override" in row["notes"]):
            continue
        if ranges(diffuse["index"]) != ((0,0), (0,0), (0,0), (255,255)):
            continue
        if "map" in s:
            # A zero response in the source must survive. Do not discard
            # unusual/specifically weighted dot products on this permutation.
            r, g, *_ = ranges(s["map"]["index"])
            if (not r[1] or not g[1] or s.get("mask",[1,0,0]) != [1,0,0]
                    or s.get("intensity",1) != 1):
                continue
        elif not s.get("missingSpecular"):
            continue
        if s.get("bumpiness", 1) != 1 or m.get("normalTexture",{}).get("scale", 1) != 1:
            continue
        row["shader"] = "4aa38282"
        row["surfaceProfile"] = "nativeTwoLayer"
        row["notes"].append("Reflective black substrate. Use the rigid rim mask on rim primitives only.")
        if "map" not in s:
            row["notes"].append("Missing specular image. Only the source scalar response is available.")


def rim_primitives(assembly):
    return {(p["node"], p["primitive"]) for corner in (getattr(assembly,"diagnostics",None) or {}).values()
            for p in corner["primitives"] if p["families"] == ["rims"]}


def finish_streams(channels, finish, count):
    payload = {}
    for slot, value in zip((1,12), MASKS[finish]):
        if channels.get(slot, ())[1:3] != (4,0x26):
            raise ValueError("Incompatible rigid vehicle material channels")
        payload[slot] = value * count
    if 13 in channels:
        if channels[13][1:3] != (4,0x26):
            raise ValueError("Incompatible third vehicle colour stream")
        payload[13] = bytes.fromhex("ff000000") * count
    return payload


def sampler_objects(f, shader):
    slots = f.ptr(shader["record_off"]+16)
    return {t["param_hash"]:f.ptr(slots+8*t["param"]) for t in shader["textures"]}


def neutral_auxiliary(f, shaders):
    """Find a stock no-overlay binding shared by both auxiliary inputs.

    Use a matching native object from this same fragment, with the right
    type and lifetime. Do not assume slot numbers or manufacture a resource.
    """
    from reference_data import texture_name_hash
    candidates = {}
    for shader in shaders:
        if not shader["textures"]:
            continue
        slots = sampler_objects(f, shader)
        if not AUX <= slots.keys():
            continue
        keys = {texture_name_hash(f, slots[k]) for k in AUX}
        if len(keys) == 1:
            candidates[next(iter(keys))] = {k:slots[k] for k in AUX}
    return next(iter(candidates.values())) if len(candidates) == 1 else {}
