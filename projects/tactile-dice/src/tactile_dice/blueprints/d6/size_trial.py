"""Fixed Mochi comparison. These dimensions are experimental, in mm."""

from dataclasses import dataclass

import cadquery as cq

from .die import cut_pips
from .geometry import rounded_cube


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
    body = cut_pips(
        rounded_cube(profile.fillet, size=profile.size),
        size=profile.size, pitch=profile.pitch,
        radius=profile.cutter_radius, depth=profile.depth,
    )
    if not body.isValid() or len(body.Solids()) != 1:
        raise ValueError(f"Invalid {profile.size} mm trial die")
    return body
