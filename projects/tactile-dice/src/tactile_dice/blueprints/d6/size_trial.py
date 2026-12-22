"""Fixed Mochi comparison. These dimensions are experimental, in mm."""

from dataclasses import dataclass

import cadquery as cq

from .die import validate_definition
from .geometry import pip_sphere, rounded_cube
from .parameters import FACE_VALUES, PIPS


@dataclass(frozen=True)
class Trial:
    size: float
    fillet: float
    pitch: float
    cutter_radius: float
    depth: float


# Preserve a tactile recess and a flat land between adjacent pips on the six.
SMALLER = (Trial(20, 3.2, 4.0, 2.0, 0.8), Trial(16, 2.5, 3.3, 1.6, 0.65))


def build_smaller(profile: Trial) -> cq.Shape:
    validate_definition()
    body = rounded_cube(profile.fillet, size=profile.size)
    for face, value in FACE_VALUES.items():
        for x, y in PIPS[value]:
            body = body.cut(pip_sphere(
                face, x * profile.pitch, y * profile.pitch, profile.depth,
                size=profile.size, radius=profile.cutter_radius,
            ))
    if not body.isValid() or len(body.Solids()) != 1:
        raise ValueError(f"Invalid {profile.size} mm trial die")
    return body
