"""Placement decisions shared by the blank, face relief and finishing tools."""


from dataclasses import dataclass

import cadquery as cq

from .geometry import face_plane, surface_profile
from .parameters import CLEARANCE, HALF, NESTED_INNER_DEPTH, POCKET_POSITION, POCKET_RADIUS

# Nominal dimensions in the shared construction frame.
PANEL_DEPTH = {"cushioned": .62, "beveled": .55}
PANEL_FIELD = 6.75


@dataclass(frozen=True)
class EdgeSpace:
    """Usable half-edge after reserving the rail and the approaching corner."""
    end: float
    start: float = 3.

    def fit(self, tool):
        # Scale around a point just beyond the contact strip. Preserve the
        # spacing within a repeat by applying the same transform to every cut.
        if self.end >= 7:
            return tool
        pivot = self.start + .94
        ratio = (self.end - pivot) / (7 - pivot)
        return tool.scale(ratio).translate((pivot * (1-ratio), 0, 0))


def edge_space(corner, scale, radius):
    end = 6.51 if radius > 5 or corner not in ("plain", "pockets") else 7.35
    if corner == "pockets":
        end = min(end, POCKET_POSITION - POCKET_RADIUS - CLEARANCE / scale)
    return EdgeSpace(end)


def marking_extent(layouts, pip_extent):
    """Maximum projected reach across all sides, in construction units.

    A spherical cutter extends far outside the die. Only its opening on
    the skin occupies the face. For splines use the actual swept outline.
    """
    extent = 0.
    for face, tools in layouts.items():
        axis = "XYZ".index(face[-1])
        for tool in tools:
            faces = tool.Faces()
            if len(faces) == 1 and faces[0].geomType() == "SPHERE":
                extent = max(extent, pip_extent)
                continue
            box = tool.BoundingBox()
            for i, bounds in enumerate(((box.xmin, box.xmax), (box.ymin, box.ymax),
                                        (box.zmin, box.zmax))):
                if i != axis:
                    extent = max(extent, -bounds[0], bounds[1])
    return extent


def framed_border(spec):
    """Only the original flat Nested Steps have a dedicated border terrace."""
    terrace = spec.face == "nested" and surface_profile(spec.base, 1.) is None
    return spec.coverage == "border" and spec.face != "plain" and not terrace


def edge_band(spec, surface):
    """Move perimeter cuts onto the edge when a neighbouring treatment uses the land."""
    if spec.edge == "plain":
        return False
    fillet = surface.fillet if surface else 0
    if spec.edge in ("channels", "wide-channels", "soft-ridges"):
        occupied = any(value != "plain" for value in (spec.texture, spec.corner, spec.face))
        paired = spec.edge == "soft-ridges" and surface and (surface.radius or fillet > 5)
        return occupied or fillet > 6 or bool(paired)
    if spec.edge in ("scallops", "ribs"):
        return fillet > 5 or spec.corner not in ("plain", "pockets")
    return True


def count_surface_plane(spec, face: str, u: float, v: float) -> cq.Plane:
    """Tangent frame on the unmarked surface at a legal count center.

    The count centers are inside the flat/crowned count-bearing region and
    the inner nested panel, clear of edge and corner treatments. Compute
    spherical and cylindrical normals from the same crown profiles used
    by the body construction.
    """
    surface = surface_profile(spec.base, 1.)
    if surface:
        return surface.plane(face, u, v)
    if framed_border(spec):
        return face_plane(face, u, v, HALF)
    if spec.face == "nested":
        return face_plane(face, u, v, HALF - NESTED_INNER_DEPTH)
    if spec.face in PANEL_DEPTH:
        return face_plane(face, u, v, HALF - PANEL_DEPTH[spec.face])
    return face_plane(face, u, v, HALF)
