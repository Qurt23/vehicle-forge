"""Private reference import experiment using OpenRage's fragment-owned texture dictionary."""
import struct
from pathlib import Path
from tempfile import TemporaryDirectory


def attach(payload, drawable, directory, embed_tool, parameter="c8e8c282", bind_owned=False, use_first_uv=False, single_layer=False):
    models = [model for model in drawable["models"] if not model["part"]]
    if not models:
        raise ValueError("no main drawable model")
    shader = drawable["shaders"][models[0]["shader_indices"][0]]
    # The importer writes the body into geometry zero of the first model of each LOD.
    first_models = {}
    for model in models:
        first_models.setdefault(model["lod"], model)
    models = list(first_models.values())
    standard = next((s for s in drawable["shaders"] if s["name_hash"] == "412da645"), None)
    if single_layer and standard is not None:
        shader = standard
        parameter = "c8e8c282"
        result = bytearray(payload)
        section_size = struct.unpack_from("<I", result, 8)[0] & ~15
        section = memoryview(result)[16:16+section_size]
        for model in models:
            table = struct.unpack_from("<Q", section, model["struct_off"] + 24)[0] - 0x50000000
            indices = model["shader_indices"]
            if table < 0 or table + 2*len(indices) > section_size or tuple(indices) != struct.unpack_from(f"<{len(indices)}H",section,table):
                raise ValueError("material index table differs from shader reflection")
            struct.pack_into("<H", section, table, standard["index"])
        payload = bytes(result)
    if parameter not in ("c8e8c282", "346394ea", "7d4f12e2"):
        raise ValueError("expected a reflected color parameter")
    keys = [slot["hash64"] for slot in shader["textures"] if slot["param_hash"] == parameter]
    if len(keys) != 1:
        raise ValueError("expected one reflected body base-color texture key")
    with TemporaryDirectory() as work:
        source = Path(work) / "input.zft"
        target = Path(work) / "embedded.zft"
        source.write_bytes(payload)
        import build_events
        build_events.run_tool([embed_tool,source,directory,keys[0],target],check=True)
        packed = target.read_bytes()
    if not bind_owned:
        return packed
    # SixNG resolves embedded shader slots by direct texture-object address.
    # Locate the owned object again, since OpenRage may move the group on growth.
    result = bytearray(packed)
    size = struct.unpack_from("<I", result, 8)[0] & ~15
    body = memoryview(result)[16:16+size]

    def word(at):
        return struct.unpack_from("<Q", body, at)[0]

    def pointer(at):
        value = word(at) - 0x50000000
        if not 0 <= value <= size-8:
            raise ValueError("invalid virtual texture relationship")
        return value

    group = pointer(pointer(24)+16)
    dictionary = pointer(group+8)
    if struct.unpack_from("<HH",body,dictionary+56) != (1,1):
        raise ValueError("expected one owned texture")
    obj = pointer(pointer(dictionary+48))
    key = int(keys[0],16)
    if word(pointer(obj+48)+8) != key:
        raise ValueError("owned texture key differs from base-color binding")
    shader_table = pointer(group+16)
    indices = {standard["index"]} if single_layer and standard is not None else {m["shader_indices"][0] for m in models}
    for index in indices:
        header = pointer(shader_table+8*index)
        slots = pointer(header+16)
        if use_first_uv:
            constants = drawable["shaders"][index]["constants"]
            buffers = sorted({c["buffer"] for c in constants})
            for c in constants:
                if c["hash"] not in ("3f4b6d62","7346b832"):
                    continue
                address = pointer(pointer(header+8)+8*buffers.index(c["buffer"]))+c["offset"]
                if c["count"] != 1 or struct.unpack_from("<f",body,address)[0] not in (0.,1.):
                    raise ValueError("unrecognized layer UV selector")
                struct.pack_into("<f",body,address,0.)

        for t in drawable["shaders"][index]["textures"]:
            if t["param_hash"] != parameter or int(t["hash64"],16) != key:
                continue
            at = slots+8*t["param"]
            if word(pointer(pointer(at)+48)+8) != key:
                raise ValueError("existing shader key disagrees with reflection")
            struct.pack_into("<Q",body,at,0x50000000+obj)
    return bytes(result)
