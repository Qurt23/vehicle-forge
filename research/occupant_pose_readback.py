"""Read native pose samples and project actual joint positions into source space.

This research utility does not predict native animation or alter model data.
"""
import json
from pathlib import Path

import numpy as np


def samples(log):
    with Path(log).open(encoding="utf-8", errors="replace") as stream:
        for line in stream:
            if "[occupant-pose] " in line:
                yield json.loads(line.split("[occupant-pose] ", 1)[1])


def source_points(joints, placement):
    """Invert the actual oriented-source-to-native geometry fit.

    Native positions use X right, Y forward, Z up. Oriented glTF positions
    use X right, Y up, Z rear. Missing native observations stay missing.
    """
    matrix = np.asarray(placement, dtype=float)
    if matrix.shape != (4,4) or not np.isfinite(matrix).all() or not np.allclose(matrix[3], [0,0,0,1]):
        raise ValueError("Invalid source placement")
    inverse = np.linalg.inv(matrix)
    result = {}
    for key, value in joints.items():
        if value is None:
            result[key] = None
            continue
        point = np.asarray(value, dtype=float)
        if point.shape != (3,) or not np.isfinite(point).all():
            raise ValueError(f"Invalid native position: {key}")
        x,y,z = point
        result[key] = (inverse @ np.array([x,z,-y,1.]))[:3].tolist()
    return result


def source_pose(sample, placement, vehicle_hash):
    """Project only a sample associated with the selected compiled vehicle."""
    if sample["vehicle"].lower() != vehicle_hash.lower():
        raise ValueError("Captured model differs from the selected project")
    return {
        "vehicle": sample["vehicle"],
        "sample": sample["sample"],
        "speed": sample.get("speed"),
        "vehicleJoints": source_points(sample["vehicleJoints"],placement),
        "occupants": {side: None if occupant is None else {
            "model": occupant["model"], "headingRad": occupant.get("headingRad"), "joints": source_points(occupant["joints"],placement)
        } for side, occupant in sample["occupants"].items()},
    }
