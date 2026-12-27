"""Deterministic screening of support-free dice and observed roll counts."""

from itertools import product
from math import cos, pi, sin, sqrt

import numpy as np

from .blueprints.d6.parameters import FACE_VALUES

# Advisory design-review threshold, not an inferred probability limit.
REVIEW_OFFSET_FRACTION = 0.005
MESH_TOLERANCE_MM = 0.01
HEIGHT_BAND_MM = 0.03
TILT_DEGREES = 5


def _unit(vector):
    return vector / np.linalg.norm(vector)


def _rest_samples(points):
    """Compare gravitational height at nominal face, edge and corner rests.

    Downward unit vector n gives COM height max((vertex - COM) dot n).
    Sample eight equally spaced directions at a five-degree tilt.
    """
    axis_faces = {(axis, sign): f"{'+' if sign > 0 else '-'}{name}"
                  for axis, name in enumerate("XYZ") for sign in (-1, 1)}
    tilt = TILT_DEGREES * pi / 180
    rows = []
    for direction in product((-1, 0, 1), repeat=3):
        axes = [(i, value) for i, value in enumerate(direction) if value]
        if not axes:
            continue
        n = _unit(np.array(direction, dtype=float))
        reference = np.eye(3)[np.argmin(np.abs(n))]
        u = _unit(np.cross(n, reference))
        v = np.cross(n, u)
        directions = [n] + [
            cos(tilt) * n + sin(tilt) * (cos(k * pi / 4) * u + sin(k * pi / 4) * v)
            for k in range(8)
        ]
        heights = np.max(points @ np.array(directions).T, axis=0)
        low = float(min(heights[1:] - heights[0]))
        high = float(max(heights[1:] - heights[0]))
        if low < -HEIGHT_BAND_MM:
            finding = "downhill"
        elif low > HEIGHT_BAND_MM:
            finding = "restoring"
        else:
            finding = "inconclusive"
        rows.append({
            "kind": ("face", "edge", "corner")[len(axes) - 1],
            "downward_faces": sorted(FACE_VALUES[axis_faces[axis]] for axis in axes),
            "height_mm": float(heights[0]),
            "min_tilt_change_mm": low,
            "max_tilt_change_mm": high,
            "finding": finding,
        })
    return sorted(rows, key=lambda row: (len(row["downward_faces"]), row["downward_faces"]))


def assess_die(die, unmarked, size_mm):
    """Assess ideal uniform-density geometry, without print supports."""
    if size_mm <= 0 or not die.isValid() or len(die.Solids()) != 1:
        raise ValueError("Expected one valid finished die with positive nominal size")
    volume = die.Volume()
    body_volume = unmarked.Volume()
    center = np.array(die.Center().toTuple())
    body_center = np.array(unmarked.Center().toTuple())
    offset = float(np.linalg.norm(center))
    # Mesh a separate copy so a coarser export cannot change the samples.
    vertices, _ = die.copy(mesh=False).tessellate(MESH_TOLERANCE_MM, 0.08)
    points = np.array([vertex.toTuple() for vertex in vertices]) - center
    return {
        "nominal_size_mm": size_mm,
        "body_volume_mm3": body_volume,
        "finished_volume_mm3": volume,
        "mark_removed_fraction": (body_volume - volume) / body_volume,
        "center_of_mass_mm": center.tolist(),
        "unmarked_center_of_mass_mm": body_center.tolist(),
        "offset_mm": offset,
        "offset_fraction_of_size": offset / size_mm,
        "offset_review_suggested": offset / size_mm >= REVIEW_OFFSET_FRACTION,
        "offset_review_fraction": REVIEW_OFFSET_FRACTION,
        "face_values": FACE_VALUES,
        "rest_samples": _rest_samples(points),
        "rest_method": {
            "tilt_degrees": TILT_DEGREES,
            "directions_per_rest": 8,
            "mesh_tolerance_mm": MESH_TOLERANCE_MM,
            "height_band_mm": HEIGHT_BAND_MM,
        },
        "limitations": (
            "Uniform-density CAD only. Rest findings describe sampled nominal "
            "orientations, not all equilibria or probabilities. Printing, "
            "finishing, friction and rolling dynamics are unmeasured."
        ),
    }


def summarize_rolls(counts, *, cocked=0, off_tray=0):
    """Report per-face Wilson 95% intervals conditional on readable rolls."""
    if len(counts) != 6 or any(type(c) is not int or c < 0 for c in (*counts, cocked, off_tray)):
        raise ValueError("Provide six non-negative integer face counts and non-negative exclusions")
    total = sum(counts)
    if not total:
        raise ValueError("At least one readable roll is required")
    z = 1.959963984540054
    rows = []
    for face, count in enumerate(counts, 1):
        p = count / total
        denom = 1 + z*z / total
        center = (p + z*z / (2*total)) / denom
        radius = z * sqrt(p*(1-p)/total + z*z/(4*total*total)) / denom
        rows.append({"face": face, "count": count, "fraction": p,
                     "wilson_95": [max(0., center-radius), min(1., center+radius)]})
    return {"readable_rolls": total, "cocked": cocked, "off_tray": off_tray,
            "attempts": total + cocked + off_tray, "faces": rows,
            "limitations": "Individual approximate 95% intervals, not simultaneous bounds. "
                           "The summary assumes comparable independent readable rolls. "
                           "Small samples cannot establish fairness."}
