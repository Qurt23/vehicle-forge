"""Resolve occupant targets and animated surfaces once, before writing any LOD."""
import numpy as np


def prepare(doc, data, config, reference, vehicle=None):
    from seat_group import (anchor_offsets, steering_position, steering_orientation,
                            steering_primitives, steering_target)
    from occupant_fit import automatic_seats
    selected = steering_primitives(doc, data, config)
    explicit = "steering_target" in config
    target = steering_position(doc, data, config, reference) if selected or explicit else None
    rotation = steering_orientation(doc, data, config, reference) if target is not None else None
    if "steering_normal" in config and rotation is None:
        raise ValueError("A steering plane needs a valid native pivot and normal")
    seats, details = automatic_seats(doc, data, config, reference, steering=target, vehicle=vehicle)
    warnings = details["warnings"]
    limits = dict(details.get("limits", {}))
    if "steering" in limits:
        limits["steeringwheel"] = limits.pop("steering")
    from donor_profiles import FIXED_PROFILES
    anchors = config.get("apply_seat_anchors", config.get("donor") not in FIXED_PROFILES)
    if type(anchors) is not bool:
        raise ValueError("Invalid native seat fitting option")
    if not anchors:
        seats = {}
    if explicit:
        limits.pop("steeringwheel", None)
    if target is not None and not explicit:
        wheel = next((b for b in reference["drawable"]["skeleton"] if b["name"]=="steeringwheel"), None)
        if (wheel is None or "steeringwheel" not in limits
                or np.linalg.norm(np.subtract(target,wheel["pivot"])) > limits["steeringwheel"]):
            warnings.append("Steering pivot outside the supported cabin. Retained the native joint and static source geometry.")
            target = rotation = None
    if target is None:
        selected = set()
    if not selected:
        warnings.append("No isolated steering wheel surface. Check source hierarchy and seat and steering targets.")
    elif rotation is None:
        warnings.append("Steering pivot identified. Keeping native column axis because the source plane is ambiguous.")
    offsets = anchor_offsets(doc, dict(config, seat_preview=seats), reference) if seats else {}
    return dict(seats=seats, offsets=offsets, limits=limits, diagnostics=details,
                steeringSource=steering_target(doc,data,config) if target is not None else None,
                steering=target, rotation=rotation, primitives=[list(key) for key in sorted(selected)])


def apply(fragment, skeleton, plan):
    from seat_group import translate
    if not plan["offsets"] and plan["steering"] is None:
        return
    fragment.v = bytearray(translate(fragment.v, skeleton, plan["offsets"], False,
                                     steering=plan["steering"], steering_rotation=plan["rotation"],
                                     automatic_limit=plan["limits"]))


def verify_owners(levels, selected):
    """Check eventual assignments after glass, lamp, panel and tier partitioning."""
    expected = {tuple(key) for key in selected}
    for level, sections in levels.items():
        seen = set()
        for section in sections:
            if "node" not in section:
                continue
            key = section["node"], section["primitive"]
            owned = section["joint"] == "steeringwheel"
            if owned != (key in expected):
                raise ValueError(f"Incorrect steering wheel owner at level {level} for {key}")
            if owned:
                seen.add(key)
        if expected != seen:
            raise ValueError(f"Missing steering surfaces at level {level}: {sorted(expected-seen)}")
