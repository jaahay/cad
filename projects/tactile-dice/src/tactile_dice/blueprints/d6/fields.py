"""Placement decisions shared by the blank, face relief and finishing tools."""


import cadquery as cq

from .geometry import CROWN_PROFILES, face_plane, surface_profile
from .parameters import HALF, NESTED_INNER_DEPTH

# Nominal dimensions in the shared construction frame.
PANEL_DEPTH = {"cushioned": .62, "beveled": .55}
PANEL_FIELD = 6.75


def framed_border(spec):
    """Only the original flat Nested Steps have a dedicated border terrace."""
    terrace = spec.face == "nested" and spec.base in ("balanced", "faceted")
    return spec.coverage == "border" and spec.face != "plain" and not terrace


def edge_band(spec):
    """Move perimeter cuts onto the edge when a neighbouring treatment uses the land."""
    if spec.edge == "plain":
        return False
    if spec.edge in ("channels", "wide-channels", "soft-ridges"):
        return (spec.texture != "plain" or spec.corner != "plain" or spec.face != "plain"
                or spec.base == "pebble" or (spec.edge == "soft-ridges" and spec.base not in
                                             ("balanced", "faceted", "mochi")))
    if spec.edge in ("scallops", "ribs"):
        return spec.base in ("pebble", "spherocube") or spec.corner not in ("plain", "pockets")
    return True


def count_surface_plane(spec, face: str, u: float, v: float) -> cq.Plane:
    """Tangent frame on the unmarked surface at a legal count center.

    The count centers are inside the flat/crowned count-bearing region and
    the inner nested panel, clear of edge and corner treatments. Compute
    spherical and cylindrical normals from the same crown profiles used
    by the body construction.
    """
    if spec.base in CROWN_PROFILES:
        return surface_profile(spec.base, 1.0).plane(face, u, v)
    if spec.base in {"mochi", "spherocube"} or framed_border(spec):
        return face_plane(face, u, v, HALF)
    if spec.face == "nested":
        return face_plane(face, u, v, HALF - NESTED_INNER_DEPTH)
    if spec.face in PANEL_DEPTH:
        return face_plane(face, u, v, HALF - PANEL_DEPTH[spec.face])
    return face_plane(face, u, v, HALF)
