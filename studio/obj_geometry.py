"""Geometry-only Wavefront input. All downstream processing uses a normal GLB."""
from pathlib import Path
import math
import os
import tempfile

from scene_output import SceneOutput


def index(value, size):
    if not value.isascii() or not value.removeprefix("-").removeprefix("+").isdigit():
        raise ValueError(f"invalid face index {value[:32]}")
    number = int(value)
    resolved = number - 1 if number > 0 else size + number
    if number == 0 or not 0 <= resolved < size:
        raise ValueError(f"face index {number} is outside the defined data")
    return resolved


def write_obj_scene(source, target):
    output = SceneOutput()
    doc = output.doc
    doc["materials"].append({"name": "Unassigned"})
    tables = {"v": [], "vt": [], "vn": []}
    corners, indices = {}, []
    label = source.stem
    face_count = 0

    def flush():
        if not indices:
            return
        attrs = {}
        for n, (key, semantic, kind) in enumerate((
            ("v", "POSITION", "VEC3"), ("vt", "TEXCOORD_0", "VEC2"), ("vn", "NORMAL", "VEC3")
        )):
            attrs[semantic] = output.accessor([tables[key][c[n]] for c in corners], kind)
        primitive = dict(attributes=attrs, indices=output.accessor(indices, "SCALAR", True), material=0)
        doc["scenes"][0]["nodes"].append(len(doc["nodes"]))
        doc["nodes"].append(dict(name=label, mesh=len(doc["meshes"])))
        doc["meshes"].append(dict(name=label, primitives=[primitive]))
        corners.clear()
        indices.clear()

    # Limit the text and the expanded Python representation independently.
    limit = 64 << 20
    with source.open("rb") as stream:
        if os.fstat(stream.fileno()).st_size > limit:
            raise ValueError("OBJ exceeds 64 MiB. Export a GLB for large models.")
        line = total = 0
        while raw := stream.readline(65537):
            line += 1
            total += len(raw)
            if len(raw) > 65536 or total > limit:
                raise ValueError(f"OBJ line {line} exceeds the import budget. Export GLB.")
            try:
                fields = raw.decode("utf-8-sig" if line == 1 else "utf-8").partition("#")[0].split()
                if not fields:
                    continue
                op, values = fields[0], fields[1:]
                if op in ("mtllib", "usemtl", "maplib", "usemap"):
                    raise ValueError(f"{op} materials are unsupported. Export GLB with embedded textures.")
                if op in ("g", "o"):
                    flush()
                    if len(doc["meshes"]) >= 10000:
                        raise ValueError("too many separate surfaces")
                    label = " ".join(values) or source.stem
                elif op == "s":
                    continue  # Explicit per-corner normals take precedence.
                elif op in tables:
                    if len(values) != (2 if op == "vt" else 3):
                        raise ValueError(f"unexpected {op} components. Export positions, UVs and normals only.")
                    if len(tables[op]) >= 1000000:
                        raise ValueError("too many source vertices. Export GLB.")
                    point = tuple(map(float, values))
                    if not all(math.isfinite(x) and abs(x) <= 3.4028234e38 for x in point):
                        raise ValueError("expected finite float32 coordinates")
                    if op == "vn":
                        length = math.hypot(*point)
                        if not length:
                            raise ValueError("zero normal")
                        point = tuple(x/length for x in point)
                    elif op == "vt":
                        point = (point[0], 1 - point[1])
                    tables[op].append(point)
                elif op == "f":
                    face_count += 1
                    if face_count > 1000000 or len(values) != 3:
                        raise ValueError("expected at most one million triangular faces. Triangulate before export.")
                    face = []
                    for token in values:
                        parts = token.split("/")
                        if len(parts) != 3 or not all(parts):
                            raise ValueError("each face corner needs position/UV/normal indices")
                        key = tuple(index(part, len(tables[k])) for part, k in zip(parts, ("v", "vt", "vn")))
                        face.append(key[0])
                        indices.append(corners.setdefault(key, len(corners)))
                    if len(set(face)) != 3:
                        raise ValueError("face repeats a position index")
                else:
                    raise ValueError(f"unsupported OBJ statement {op[:40]}. Export a triangulated GLB.")
            except ValueError as exc:
                raise ValueError(f"OBJ line {line}: {exc}") from exc
    flush()
    if not doc["meshes"]:
        raise ValueError("No indexed triangle surfaces found in OBJ.")
    output.write(target)


def import_obj(ui, source, review):
    from activity import read_task, CancelledError
    from document_loader import project_directory
    folder = target = None
    opened = False
    try:
        folder = Path(tempfile.mkdtemp(prefix="model-", dir=project_directory()))
        target = folder / (source.stem + ".glb")
        read_task(ui, "Converting indexed OBJ geometry…", lambda: write_obj_scene(source, target))
        opened = ui.open(target, confirmed=True, review=review, import_folder=folder)
        if opened:
            ui.say("OBJ geometry only. Assign materials before compiling.", "warning")
        return opened
    except CancelledError:
        ui.statusBar().showMessage("Import cancelled", 4000)
        return False
    except (OSError, ValueError) as exc:
        ui.activity.failed("Could not import " + source.name, exc, lambda: ui.open(source))
        return False
    finally:
        if folder and not opened:
            # Only the just-created conversion belongs to this attempt.
            target.unlink(missing_ok=True)
            folder.rmdir()
