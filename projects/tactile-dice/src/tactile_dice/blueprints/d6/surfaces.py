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
