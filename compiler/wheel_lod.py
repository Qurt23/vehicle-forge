"""Reduce rigid wheel primitives in hub space without welding opposite faces."""
import numpy as np


def simplify(points, normals, uv, indices, pivot, grid):
    # Work per source primitive. Only an edge in the original topology can
    # join two vertices, so a nearby spoke, split UV or brake is not a target.
    faces = np.asarray(indices, dtype=np.intp).reshape(-1, 3)
    if not len(faces):
        return indices
    xyz = np.asarray(points, dtype=float) - pivot
    ns = np.asarray(normals, dtype=float)
    cells = np.rint(xyz / grid)
    axis = np.argmax(abs(ns), axis=1)
    side = np.sign(ns[np.arange(len(ns)), axis]) * (axis + 1)
    a, b = faces.ravel(), faces[:, [1, 2, 0]].ravel()
    shared = (cells[a] == cells[b]).all(axis=1) & (side[a] == side[b])
    a, b = a[shared], b[shared]
    original = np.arange(len(points))
    remap = original.copy()
    # Find connected components within each cell. Choose a real vertex so
    # every surviving corner keeps its own UV, normal and other attributes.
    while True:
        left, right = remap[a], remap[b]
        if np.array_equal(left, right):
            break
        np.minimum.at(remap, np.maximum(left, right), np.minimum(left, right))
        remap = remap[remap]
    while not np.array_equal(remap, remap[remap]):
        remap = remap[remap]

    def face_vectors(tris):
        x, y, z = xyz[tris].transpose(1, 0, 2)
        return np.cross(y-x, z-x)

    def signed_uv(tris):
        x, y, z = tex[tris].transpose(1, 0, 2)
        u, v = (y-x).T
        s, t = (z-x).T
        return u*t - s*v

    if uv is not None:
        tex = np.asarray(uv, dtype=float)
    # Split the clusters responsible for inverted triangles. This preserves
    # winding under culling and retains the original tangent handedness.
    while True:
        mapped = remap[faces]
        a, b, c = mapped.T
        keep = (a != b) & (b != c) & (a != c)
        if not keep.any():
            return indices
        moved = keep & (mapped != faces).any(axis=1)
        before, after = faces[moved], mapped[moved]
        new = face_vectors(after)
        bad = (new * face_vectors(before)).sum(axis=1) <= 0
        bad |= (new * ns[after].sum(axis=1)).sum(axis=1) < 0
        if uv is not None:
            bad |= signed_uv(before) * signed_uv(after) < 0
        if not bad.any():
            return mapped[keep].ravel().tolist()
        split = np.isin(remap, after[bad])
        remap[split] = original[split]
