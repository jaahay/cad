"""Closed, continuous face-local count-mark outlines in millimeters."""

import math


def _symmetric_profile(half):
    """Mirror a right-hand contour from the top center to the bottom center."""
    return (*half, *((-x, y) for x, y in reversed(half[1:-1])))


# Soft caricatures defined by their silhouettes; no tiny eyes, disconnected
# details, interior holes or separate pieces. Ears, beaks, tails and fins
# have broad connections to the main outline.
_CARICATURES = {
    "bear": _symmetric_profile((
        (0, 0.95), (0.48, 0.95), (0.85, 1.12), (0.85, 1.52),
        (1.15, 1.75), (1.53, 1.60), (1.72, 1.27), (1.58, 0.94),
        (1.38, 0.73), (1.65, 0.30), (1.68, -0.30), (1.37, -0.83),
        (0.80, -1.18), (0, -1.30),
    )),
    "cat": _symmetric_profile((
        (0, 0.82), (0.60, 0.91), (1.18, 1.60), (1.37, 1.57),
        (1.52, 1.20), (1.55, 0.55), (1.78, 0.12), (1.65, -0.51),
        (1.12, -1.00), (0.55, -1.17), (0, -1.20),
    )),
    "bunny": _symmetric_profile((
        (0, 0.40), (0.33, 0.50), (0.38, 1.22), (0.51, 1.77),
        (0.70, 1.88), (0.90, 1.72), (1.02, 1.17), (0.92, 0.49),
        (1.31, 0.10), (1.42, -0.38), (1.17, -0.88), (0.70, -1.26),
        (0, -1.40),
    )),
    "puppy": _symmetric_profile((
        (0, 1.30), (0.55, 1.28), (0.98, 1.06), (1.48, 1.04),
        (1.75, 0.71), (1.84, 0.15), (1.72, -0.42), (1.44, -0.60),
        (1.24, -0.28), (1.07, -0.76), (0.65, -1.14), (0, -1.26),
    )),
    "fox": _symmetric_profile((
        (0, 0.75), (0.48, 0.79), (1.10, 1.70), (1.32, 1.62),
        (1.45, 0.90), (1.40, 0.50), (1.75, 0.15), (1.60, -0.19),
        (0.95, -0.65), (0.48, -1.00), (0, -1.30),
    )),
    "duckling": (
        (0.55, 1.52), (1.00, 1.50), (1.30, 1.18), (1.30, 0.83),
        (1.66, 0.76), (1.82, 0.55), (1.66, 0.37), (1.25, 0.33),
        (1.10, 0), (1.48, -0.40), (1.12, -0.95), (0.45, -1.20),
        (-0.45, -1.20), (-1.27, -0.85), (-1.67, -0.38), (-1.80, 0.18),
        (-1.60, 0.32), (-1.12, 0.08), (-0.56, 0.15), (-0.15, 0.50),
        (0.12, 1.12),
    ),
    "whale": (
        (-1.85, 0.05), (-1.65, 0.65), (-1.05, 0.95), (-0.25, 0.91),
        (0.45, 0.63), (0.90, 0.35), (1.18, 0.50), (1.42, 0.90),
        (1.75, 0.90), (1.81, 0.60), (1.63, 0.25), (1.82, -0.02),
        (1.70, -0.32), (1.36, -0.26), (1.15, -0.20), (0.74, -0.51),
        (0.24, -0.73), (-0.43, -0.95), (-1.08, -0.85), (-1.65, -0.45),
    ),
    "turtle": _symmetric_profile((
        (0, 1.85), (0.33, 1.73), (0.48, 1.45), (0.36, 1.15),
        (0.85, 1.04), (1.35, 1.38), (1.60, 1.15), (1.38, 0.76),
        (1.55, 0.31), (1.47, -0.21), (1.26, -0.58), (1.54, -0.99),
        (1.32, -1.28), (0.91, -1.02), (0.40, -1.30), (0, -1.65),
    )),
    "balloon": _symmetric_profile((
        (0, 1.75), (0.75, 1.58), (1.22, 1.12), (1.28, 0.40),
        (1.03, -0.25), (0.65, -0.70), (0.35, -1.03),
        (0.43, -1.45), (0.23, -1.57), (0, -1.57),
    )),
    "rocket": _symmetric_profile((
        (0, 1.80), (0.38, 1.50), (0.68, 0.95), (0.79, 0.30),
        (0.78, -0.40), (1.35, -0.85), (1.42, -1.35), (1.10, -1.46),
        (0.72, -1.22), (0.52, -1.36), (0, -1.45),
    )),
}


def motif_outline(motif: str) -> tuple[tuple[float, float], ...]:
    """Return one ordered, periodic outline with no repeated closing point."""
    if motif in _CARICATURES:
        return _CARICATURES[motif]

    points = []

    for i in range(64):
        t = 2.0 * math.pi * i / 64

        if motif == "heart":
            x = 1.8 * math.sin(t) ** 3
            y = 0.11 * (
                13 * math.cos(t)
                - 5 * math.cos(2 * t)
                - 2 * math.cos(3 * t)
                - math.cos(4 * t)
                + 1.5
            )
        elif motif == "flower":
            radius = 1.45 + 0.38 * math.cos(5 * t)
            x = radius * math.cos(t)
            y = radius * math.sin(t)
        elif motif == "star":
            # Five rounded tips; the second harmonic narrows the tips
            # relative to the softer, wider flower petals.
            radius = 1.37 + 0.42 * math.cos(5 * t) + 0.12 * math.cos(10 * t)
            x = radius * math.sin(t)
            y = radius * math.cos(t)
        elif motif == "bean":
            # One smooth kidney outline, without internal dimples or holes.
            x = 1.75 * math.cos(t)
            y = 1.05 * math.sin(t) + 0.66 * math.cos(2 * t) + 0.20
        elif motif == "shell":
            # A narrow rounded hinge and broad, shallow-scalloped fan.
            # No separate ribs or decorative islands.
            s = math.sin(t)
            x = (1.30 + 0.52 * s) * math.cos(t)
            y = 1.55 * s + 0.13 * max(0.0, s) ** 2 * math.cos(5 * x)
        elif motif == "reed":
            # A quiet bamboo-like stem with rounded ends and a gentle waist.
            s = math.sin(t)
            x = 0.76 * math.cos(t) * (1.0 + 0.9 * s ** 2)
            y = 1.85 * s
        elif motif == "leaf":
            c = math.cos(t)
            x = 1.10 * c * (0.35 + 0.65 * c ** 2)
            y = 1.82 * math.sin(t)
        elif motif == "droplet":
            s = math.sin(t)
            x = (1.20 - 0.45 * s) * math.cos(t)
            y = 1.75 * s
        elif motif == "diamond":
            c, s = math.cos(t), math.sin(t)
            x = 1.65 * c * (0.35 + 0.65 * abs(c))
            y = 1.65 * s * (0.35 + 0.65 * abs(s))
        elif motif == "fish":
            # A wide body, connected tail and no separate eye or scales.
            c = math.cos(t)
            waist = 0.50 * math.exp(-((c - 0.48) / 0.22) ** 2)
            tail = 0.90 * math.exp(-((c - 0.92) / 0.24) ** 2)
            x = 1.80 * c
            y = math.sin(t) * (1.03 - waist + tail)
        elif motif == "acorn":
            s = math.sin(t)
            shoulder = 0.24 * math.exp(-((s - 0.4) / 0.22) ** 2)
            x = (1.20 + 0.35 * s + shoulder) * math.cos(t)
            y = 1.68 * s
        elif motif == "cloud":
            s = math.sin(t)
            x = 1.78 * math.cos(t)
            y = 1.03 * s + 0.26 * max(0.0, s) * math.cos(4.7 * x)
        elif motif == "crescent":
            # Open concavity at the right, rather than an enclosed void.
            x = 1.15 * math.cos(t) - 0.80 * math.cos(2 * t) + 0.40
            y = 1.75 * math.sin(t)
        else:
            raise ValueError(f"Unknown motif: {motif}")

        points.append((x, y))

    return tuple(points)
