"""Subtractive decorations in a local XY face, with the outer skin at Z=0."""

import cadquery as cq

from .geometry import FACES, face_plane
from .parameters import HALF


def cut_faces(body, cutter):
    tools = [cutter.moved(face_plane(face, 0, 0, HALF).location) for face in FACES]
    return body.cut(*tools)


def _panel(width, depth, corner, *, angular=False):
    blank = cq.Workplane("XY", origin=(0, 0, -depth)).box(
        width, width, depth + 1, centered=(True, True, False)
    ).edges("|Z")
    return blank.chamfer(corner) if angular else blank.fillet(corner)


def _groove(width, corner, thickness):
    outer = _panel(width, 0.42, corner)
    core = _panel(width - 2 * thickness, 0.6, corner - thickness)
    return outer.val().cut(core.val())


# Flat count fields use these same offsets for the motif tangent planes.
PANEL_DEPTH = {"cushioned": 0.62, "beveled": 0.55}


def decorate_face(body, face):
    if face == "frame":
        tool = _groove(17.2, 2.6, 1.1)
    elif face == "contour":
        tool = _groove(17.4, 3.3, 0.55).fuse(_groove(15.2, 2.2, 0.55))
    elif face == "cushioned":
        tool = _panel(17.2, PANEL_DEPTH[face], 2.6).edges("<Z").fillet(1.3).val()
    elif face == "beveled":
        tool = _panel(17.2, PANEL_DEPTH[face], 2.4, angular=True).edges("<Z").chamfer(1).val()
    else:
        raise ValueError(face)
    return cut_faces(body, tool)


def _strip(texture):
    """A repeatable 13 x 1.6 mm band. Keep all relief below the face."""
    def slot(x, y, length, width, depth, angle=0):
        return (cq.Workplane("XY", origin=(x, y, -depth))
                .slot2D(length, width, angle).extrude(depth + 0.5).val())

    if texture == "satin":
        return [slot(0, y, 13, 0.44, 0.16) for y in (-0.41, 0.41)]
    if texture == "ripples":
        points = [(i * 1.55, 0.37 * (-1)**i) for i in range(-4, 5)]
        return [(cq.Workplane("XY", origin=(0, 0, -0.28))
                 .spline(points).line(0, 0.55)
                 .spline([(x, y + 0.55) for x, y in reversed(points[:-1])],
                         includeCurrent=True).close().extrude(0.8).val()
                 .translate((0, -0.275, 0)))]
    if texture == "woven":
        return [slot(i * 1.52, 0, 1.48, 0.64, 0.30, 48 * (-1)**i)
                for i in range(-4, 5)]
    if texture == "grain":
        return [slot(i * 1.15, 0.28 * (-1)**i, 0.85, 0.5, 0.22, (i * 73) % 180)
                for i in range(-5, 6)]
    if texture == "fluted":
        return [slot(i * 1.4, 0, 1.54, 0.74, 0.34, 90) for i in range(-4, 5)]
    if texture == "hammered":
        return [cq.Workplane("XY").sphere(1.15).val().translate((i * 1.74, 0, 0.85))
                for i in range(-3, 4)]
    raise ValueError(texture)


def apply_texture(body, texture, inset):
    # Repeat the same band on all four sides, clear of both the 6.75 mm
    # inner panel boundary and the outer land that supports a face-down die.
    strip = cq.Compound.makeCompound(_strip(texture)).translate((0, 7.75, -inset))
    cutter = cq.Compound.makeCompound([
        strip.rotate((0, 0, 0), (0, 0, 1), angle) for angle in range(0, 360, 90)
    ])
    return cut_faces(body, cutter)
