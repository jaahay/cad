"""Deterministic screening of support-free dice and observed roll counts."""

from itertools import product
from math import cos, pi, sin, sqrt

import numpy as np

from .blueprints.d6.parameters import FACE_VALUES

# Advisory design-review threshold, not an inferred probability limit.
REVIEW_OFFSET_FRACTION = 0.005
MESH_DEFLECTION = 0.01
MESH_ANGULAR_TOLERANCE_RAD = 0.08
HEIGHT_BAND_MM = 0.03
TILT_DEGREES = 5


def _unit(vector):
    return vector / np.linalg.norm(vector)


def _rest_samples(points, height_band):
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
        if low < -height_band:
            finding = "downhill"
        elif low > height_band:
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


def screen_die(die, size_mm):
    """Screen one finished solid, without rebuilding its unmarked body."""
    if size_mm <= 0 or not die.isValid() or len(die.Solids()) != 1:
        raise ValueError("Expected one valid finished die with positive nominal size")
    volume = die.Volume()
    center = np.array(die.Center().toTuple())
    offset = float(np.linalg.norm(center))
    # Mesh a separate copy so a coarser export cannot change the samples.
    vertices, _ = die.copy(mesh=False).tessellate(MESH_DEFLECTION, MESH_ANGULAR_TOLERANCE_RAD)
    points = np.array([vertex.toTuple() for vertex in vertices]) - center
    height_band = HEIGHT_BAND_MM * size_mm / 24
    report = {
        "nominal_size_mm": size_mm,
        "finished_volume_mm3": volume,
        "center_of_mass_mm": center.tolist(),
        "offset_mm": offset,
        "offset_fraction_of_size": offset / size_mm,
        "offset_review_suggested": offset / size_mm >= REVIEW_OFFSET_FRACTION,
        "offset_review_fraction": REVIEW_OFFSET_FRACTION,
        "face_values": FACE_VALUES,
        "rest_samples": _rest_samples(points, height_band),
        "rest_method": {
            "tilt_degrees": TILT_DEGREES,
            "directions_per_rest": 8,
            "mesh_deflection": MESH_DEFLECTION,
            "mesh_angular_tolerance_rad": MESH_ANGULAR_TOLERANCE_RAD,
            "height_band_mm": height_band,
        },
        "limitations": (
            "Assumes a solid with uniform density. The rest check samples a few "
            "tilts and cannot predict how often each face will come up. Printing, "
            "finishing and surface friction may change how the die rolls."
        ),
    }
    report["quality_notes"] = quality_notes(report)
    return report


def quality_notes(report):
    """Explain potentially consequential findings without asserting fairness."""
    notes = []
    if report["offset_review_suggested"]:
        notes.append(f"The center of mass is {report['offset_mm']:.3f} mm off-center "
                     f"({100 * report['offset_fraction_of_size']:.2f}% of die size). "
                     "Check the printed die for uneven rolling.")
    faces = sorted(7 - row["downward_faces"][0] for row in report["rest_samples"]
                   if row["kind"] == "face" and row["finding"] == "downhill")
    if faces:
        notes.append("May tip away from face-up results " + ", ".join(map(str, faces))
                     + ". Try a flatter body or test these landings.")
    for kind in ("edge", "corner"):
        if any(row["finding"] == "restoring" for row in report["rest_samples"]
               if row["kind"] == kind):
            notes.append(f"May stop on an {kind}." if kind == "edge" else
                         "May stop on a corner.")
    for kind in ("face", "edge", "corner"):
        positions = ["–".join(map(str, row["downward_faces"])) for row in report["rest_samples"]
                     if row["kind"] == kind and row["finding"] == "inconclusive"]
        if positions:
            label = kind + ("s" if len(positions) > 1 else "")
            notes.append(f"With {label} {', '.join(positions)} down, the tilt test is uncertain."
                         " Check whether the printed die stays there or tips over.")
    return notes


def design_notes(spec):
    """Known size-related considerations separate from geometric balance."""
    from .blueprints.d6.body import resolve_body_spec
    from .blueprints.d6.design import intensity_depth
    from .blueprints.d6.size_trial import PROFILES
    from .blueprints.d6.texture import DEPTH

    notes = []
    body = resolve_body_spec(spec.body)
    if body.texture != "plain":
        marking = (PROFILES[spec.size].standard_depth * intensity_depth(spec.intensity)
                   / intensity_depth("standard"))
        if body.coverage == "full" and DEPTH[body.strength] * 2 >= marking:
            notes.append("Texture depth reaches at least half the marking depth. "
                         "If the numbers are hard to feel, lower Texture depth or increase Number depth.")
        if spec.size == "16" and (body.strength == "subtle" or
                                  body.texture in {"satin", "linen", "grain", "stippled"}):
            notes.append("Fine texture may soften at 16 mm. Check the sliced layers "
                         "near the 1–2 edge before printing a batch.")
    if spec.size != "16":
        return notes
    if spec.number_style == "mahjong-bamboo":
        notes.append("Compact bamboo stalks omit fine joints at 16 mm.")
    if spec.number_style != "pips":
        notes.append("Fine markings may be less distinct at 16 mm. Try 20 or 24 mm "
                     "if the printed details are hard to feel.")
    return notes


def assess_die(die, unmarked, size_mm):
    """Include the unmarked reference for detailed development comparisons."""
    report = screen_die(die, size_mm)
    body_volume = unmarked.Volume()
    report.update({
        "body_volume_mm3": body_volume,
        "unmarked_center_of_mass_mm": list(unmarked.Center().toTuple()),
        "mark_removed_fraction": (body_volume - report["finished_volume_mm3"]) / body_volume,
    })
    return report


def summarize_rolls(counts, *, cocked=0, off_tray=0):
    """Report per-face Wilson 95% intervals conditional on readable rolls."""
    if len(counts) != 6 or any(type(c) is not int or c < 0 for c in (*counts, cocked, off_tray)):
        raise ValueError("Provide six non-negative integer face counts and non-negative exclusions")
    total = sum(counts)
    if total + cocked + off_tray == 0:
        raise ValueError("Record at least one roll attempt")
    z = 1.959963984540054
    rows = []
    for face, count in enumerate(counts, 1):
        if not total:
            rows.append({"face": face, "count": count, "fraction": None, "wilson_95": None})
            continue
        p = count / total
        denom = 1 + z*z / total
        center = (p + z*z / (2*total)) / denom
        radius = z * sqrt(p*(1-p)/total + z*z/(4*total*total)) / denom
        rows.append({"face": face, "count": count, "fraction": p,
                     "wilson_95": [max(0., center-radius), min(1., center+radius)]})
    return {"readable_rolls": total, "cocked": cocked, "off_tray": off_tray,
            "attempts": total + cocked + off_tray, "faces": rows,
            "limitations": (
                "The approximate 95% ranges show uncertainty in each face's estimated chance, "
                "assuming comparable independent rolls. Small samples cannot prove fairness."
                if total else "No readable rolls. Face percentages and ranges cannot be calculated."
            )}
