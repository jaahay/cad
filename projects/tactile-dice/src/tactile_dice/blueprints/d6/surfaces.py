"""Subtractive decorations in a local XY face, with the outer skin at Z=0."""

import cadquery as cq

from .geometry import FACES, face_plane
from .parameters import HALF
from .texture import DEPTH, cup_on_surface
from . import patterns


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


def decorate_face(body, face, scale=1.0):
    if face == "frame":
        tool = _groove(17.2, 2.6, 1.1)
    elif face == "contour":
        width = max(0.55, 0.4 / scale)
        tool = _groove(17.4, 3.3, width).fuse(_groove(17.4 - 4 * width, 3.3 - 2 * width, width))
    elif face == "cushioned":
        tool = _panel(17.2, PANEL_DEPTH[face], 2.6).edges("<Z").fillet(1.3).val()
    elif face == "beveled":
        tool = _panel(17.2, PANEL_DEPTH[face], 2.4, angular=True).edges("<Z").chamfer(1).val()
    else:
        raise ValueError(face)
    return cut_faces(body, tool)


def slot(x, y, length, width, depth, angle=0):
    return (cq.Workplane("XY", origin=(x, y, -depth))
            .slot2D(length, width, angle).extrude(depth + 0.5).val())


def _terrace_strip(texture):
    if texture == "woven":
        return [slot(i * 1.64, 0, 1.12, 0.62, 0.36, 34 * (-1)**i) for i in range(-3, 4)]
    if texture == "grain":
        return [slot(i * 1.48, 0.07 * (-1)**i, 0.78, 0.61, 0.30, i * 73) for i in range(-4, 5)]
    if texture == "fluted":
        return [slot(i * 1.4, 0, 0.98, 0.64, 0.36, 90) for i in range(-4, 5)]
    if texture == "hammered":
        return [cq.Workplane("XY").sphere(0.55).val().translate((i * 2, 0, 0.26))
                for i in range(-3, 4)]
    if texture == "satin":
        return [slot(0, 0, 13, 0.65, 0.24)]
    return _strip(texture, ripple_height=0.14)


def _strip(texture, scale=1.0, *, ripple_height=0.27):
    """A repeatable 13 x 1.6 mm band. Keep all relief below the face."""

    # Reduce repeats on compact dice to keep cuts and intervening lands
    # wide enough for a 0.4 mm nozzle after conversion to physical units.
    if scale < 1:
        if texture == "satin":
            if scale < 0.8:
                return [slot(0, 0, 13, 0.65, 0.24)]
            return [slot(0, y, 13, 0.5, 0.21) for y in (-0.51, 0.51)]
        if texture == "woven":
            return [slot(i * 1.85, 0, 1.36, 0.68, 0.36, 48 * (-1)**i)
                    for i in range(-3, 4)]
        if texture == "grain":
            return [slot(i * 1.55, 0.24 * (-1)**i, 0.9, 0.64, 0.29, (i * 73) % 180)
                    for i in range(-4, 5)]
        if texture == "hammered":
            return [cq.Workplane("XY").sphere(0.8).val().translate((i * 2.25, 0, 0.5))
                    for i in range(-2, 3)]
    if texture == "satin":
        return [slot(0, y, 13, 0.44, 0.16) for y in (-0.48, 0.48)]
    if texture == "ripples":
        points = [(i * 1.55, ripple_height * (-1)**i) for i in range(-4, 5)]
        return [(cq.Workplane("XY", origin=(0, 0, -0.28))
                 .spline(points).line(0, 0.72)
                 .spline([(x, y + 0.72) for x, y in reversed(points[:-1])],
                         includeCurrent=True).close().extrude(0.8).val()
                 .translate((0, -0.36, 0)))]
    if texture == "woven":
        return [slot(i * 1.52, 0, 1.26, 0.64, 0.30, 48 * (-1)**i)
                for i in range(-4, 5)]
    if texture == "grain":
        return [slot(i * 1.15, 0.28 * (-1)**i, 0.85, 0.5, 0.22, (i * 73) % 180)
                for i in range(-5, 6)]
    if texture == "fluted":
        return [slot(i * 1.4, 0, 1.54, 0.74, 0.34, 90) for i in range(-4, 5)]
    if texture == "hammered":
        return [cq.Workplane("XY").sphere(0.80).val().translate((i * 2.04, 0, 0.50))
                for i in range(-3, 4)]
    raise ValueError(texture)


def _border_cells(texture, scale, strength):
    depth = DEPTH[strength] / scale
    # One row within the compact 1.65 mm construction terrace.
    cells = []
    count = int(6 * scale / 1.45)
    for i in range(-count, count + 1):
        x = i * 1.45 / scale
        wp = cq.Workplane("XY", origin=(x, 0, -depth))
        if texture == "wood-grain":
            cells.append(slot(x, .08 * (-1)**i, 1.04 / scale, .45 / scale, depth, 9 * (-1)**i))
            continue
        if texture == "linen":
            wp = wp.slot2D(.91 / scale, .46 / scale, 90 * (i % 2))
        elif texture == "pebbled-leather":
            wp = wp.ellipse(.49 / scale, .31 / scale, i * 23)
        elif texture == "stippled":
            wp = wp.circle(.27 / scale)
        elif texture in ("honeycomb", "knurled"):
            wp = wp.polygon(6 if texture == "honeycomb" else 4, .93 / scale)
        else:
            raise ValueError(texture)
        cells.append(wp.extrude(depth + .5).val())
    return cells


def _curved_border(body, surface, texture, row, depth):
    # Keep the strip outside the count field. Reuse each planar footprint,
    # changing only the floor so each groove follows its local surface.
    # The outermost 16 mm Mochi pip ends at 6.89 in the construction
    # frame. Even a 1.54-wide flute leaves over 0.4 physical mm clear.
    center = 8.4
    if texture == "hammered":
        cups = []
        for face in FACES:
            for x in (-5.4, -3.6, -1.8, 0, 1.8, 3.6, 5.4):
                for u, v in ((x, center), (x, -center), (center, x), (-center, x)):
                    cups.append(cup_on_surface(surface, face, u, v, .62, depth))
        return body.cut(*cups)
    posts = []
    for tool in row:
        floor = min(tool.Faces(), key=lambda f: f.Center().z)
        post = cq.Solid.extrudeLinear(floor.outerWire(), floor.innerWires(), (0, 0, 3.5))
        posts.append(post.translate((0, center, -3 - floor.Center().z)))
    strip = cq.Compound.makeCompound(posts)
    frame = cq.Compound.makeCompound([strip.rotate((0, 0, 0), (0, 0, 1), angle)
                                       for angle in range(0, 360, 90)])
    core = surface.solid(depth)
    for face in FACES:
        body = body.cut(frame.moved(face_plane(face, 0, 0, HALF).location).cut(core))
    return body


def apply_texture(body, texture, inset, scale=1.0, strength="distinct", *, surface=None):
    # Repeat the same band on all four sides, clear of both the 6.75 mm
    # inner panel boundary and the outer land that supports a face-down die.
    center = 7.75
    if inset and scale < 1:
        # The compact terrace runs from 6.75 to 8.4. Shorten transverse
        # cuts and center them so they cannot nick either step wall.
        center = (6.75 + 8.4) / 2
    if texture in {"satin", "ripples", "woven", "grain", "fluted", "hammered"}:
        row = _terrace_strip(texture) if inset and scale < 1 else _strip(texture, scale)
        # Keep existing borders at their original depth. Change only the
        # recess depth, keeping the same lateral registration on every face.
        if surface is None and strength != "distinct":
            # Keep at least 0.06 mm between settings when a historical band
            # already approaches or exceeds the usual physical depth target.
            original = -row[0].BoundingBox().zmin * scale
            target = (min(DEPTH[strength], original - .06) if strength == "subtle"
                      else max(DEPTH[strength], original + .06))
            row = [tool.translate((0, 0, (original-target)/scale)) for tool in row]
    else:
        row = (list(patterns.border(texture, scale, DEPTH[strength]))
               if texture in patterns.OPTIONS else _border_cells(texture, scale, strength))
    if surface:
        return _curved_border(body, surface, texture, row, DEPTH[strength] / scale)
    strip = cq.Compound.makeCompound(row).translate((0, center, -inset))
    cutter = cq.Compound.makeCompound([
        strip.rotate((0, 0, 0), (0, 0, 1), angle) for angle in range(0, 360, 90)
    ])
    return cut_faces(body, cutter)
