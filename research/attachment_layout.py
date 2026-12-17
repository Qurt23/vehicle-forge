"""Inspect the stored attachment layout used in the historical panel trials."""
import argparse
import json
import os
from pathlib import Path
import struct


def inspect(path):
    with path.open("rb") as source:
        header = source.read(16)
        if len(header) != 16 or header[:8] != b"RSC8\x62\x1f\0\0":
            raise ValueError("Expected a loose stored version 0x62 fragment")
        virtual, physical = struct.unpack_from("<II", header, 8)
        system_size, graphics_size = virtual & ~15, physical & ~15
        if (virtual & 15, physical & 15) != (6, 2) or not (
            0 < system_size < 1 << 28 and 0 < graphics_size < 1 << 28
            and os.fstat(source.fileno()).st_size == 16 + system_size + graphics_size
        ):
            raise ValueError("Invalid stored fragment section lengths")
        system = source.read(system_size)
        if len(system) != system_size:
            raise ValueError("Truncated system section")

    def get(fmt, offset):
        if not 0 <= offset <= len(system) - struct.calcsize(fmt):
            raise ValueError("Field outside system section")
        return struct.unpack_from(fmt, system, offset)[0]

    def pointer(field, size, base=0x50000000):
        offset = get("<Q", field) - base
        length = len(system) if base == 0x50000000 else graphics_size
        if not 0 <= offset <= length - size:
            raise ValueError("Pointer outside declared section")
        return offset

    page_map = pointer(8, 10)
    drawable = pointer(24, 112)
    tiers = []
    geometry_budget = 65536
    for level in range(4):
        field = drawable + 80 + 8 * level
        if not get("<Q", field):
            continue
        models = pointer(field, 10)
        model_count = get("<H", models + 8)
        geometry_count = 0
        if model_count:
            model_table = pointer(models, 8 * model_count)
            for i in range(model_count):
                model = pointer(model_table + 8 * i, 18)
                count = get("<H", model + 16)
                geometry_count += count
                geometry_budget -= count
                if geometry_budget < 0:
                    raise ValueError("Attachment inspection exceeds geometry budget")
                if not count:
                    continue
                geometries = pointer(model + 8, 8 * count)
                for j in range(count):
                    geom = pointer(geometries + 8 * j, 72)
                    vertex = pointer(geom + 8, 32)
                    index = pointer(pointer(geom + 64, 8), 32)
                    for buffer in (vertex, index):
                        size = 4 * get("<I", buffer + 8)
                        if not size:
                            raise ValueError("Empty attachment buffer")
                        pointer(buffer + 24, size, 0x60000000)
        tiers.append({"level": level, "models": model_count, "geometries": geometry_count})
    return {"virtualPages": get("<B", page_map + 8),
            "physicalPages": get("<B", page_map + 9), "tiers": tiers}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fragment", type=Path, help="authorized, already exported loose resource")
    args = parser.parse_args()
    try:
        print(json.dumps(inspect(args.fragment), indent=2))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
