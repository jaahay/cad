"""Recessed face detail. Pattern coordinates and clearances are physical mm."""
from math import asin, ceil, cos, degrees, sin, sqrt

import cadquery as cq

from .geometry import face_plane
from .parameters import HALF, NESTED_INNER_DEPTH

DEPTH = {"subtle": 0.14, "distinct": 0.22, "pronounced": 0.30}
MARGIN = 0.42


def _line_runs(kind, extent, clear):
    """Clip flowing grooves into printable runs. Leave a gap at each marking."""
    pitch, width = {"satin": (1.05, .48), "fluted": (1.7, .88),
                    "ripples": (1.55, .52), "wood-grain": (1.45, .49)}[kind]
    bend = {"ripples": .33, "wood-grain": .34}.get(kind, 0)
    n = int((extent - width / 2 - bend) / pitch)
    span = extent - width / 2
    steps = ceil(2 * span / .24)
    for row in range(-n, n + 1):
        run = []
        for i in range(steps + 2):
            x = -span + i * (2 * span / steps)
            y = row * pitch
            if kind == "ripples":
                y += bend * sin(1.25 * x)
            elif kind == "wood-grain":
                y += .19 * sin(.82 * x + row * .65) + .15 * cos(.48 * x - row * .46)
            # Every point between samples lies within another 0.14 mm.
            if i <= steps and clear(x, y, width / 2 + .14):
                run.append((x, y))
            else:
                if len(run) >= 5:
                    yield run, width, bend
                run = []


def _grooves(kind, extent, depth, clear):
    for points, width, bend in _line_runs(kind, extent, clear):
        x, y = points[0]
        end = points[-1][0]
        floor = cq.Workplane("XY", origin=(0, 0, -depth))
        if bend:
            low = [(a, b - width / 2) for a, b in points]
            high = [(a, b + width / 2) for a, b in reversed(points)]
            path = (floor.spline(low).lineTo(*high[0])
                    .spline(high[1:], includeCurrent=True).close())
        else:
            path = floor.center((x + end) / 2, y).slot2D(end - x + width, width)
        yield path.extrude(depth + .25).val()


def _tiles(kind, extent, depth, clear):
    """Repeat distinct cells without fusing intersecting cutter lattices."""
    pitch, radius = {
        "woven": (2.0, .75), "grain": (1.52, .53), "hammered": (1.94, .72),
        "linen": (1.62, .57), "pebbled-leather": (1.74, .62),
        "honeycomb": (2.12, .82), "knurled": (1.82, .66), "stippled": (1.30, .32),
    }[kind]
    stagger = kind in ("honeycomb", "pebbled-leather", "hammered", "knurled")
    dy = pitch * sqrt(3) / 2 if stagger else pitch
    n = ceil(extent / dy)
    for j in range(-n, n + 1):
        for i in range(-n, n + 1):
            x = dy * i
            y = pitch * (j + (.5 if stagger and i % 2 else 0))
            if max(abs(x), abs(y)) + radius > extent or not clear(x, y, radius):
                continue
            phase = 7 * i + 13 * j
            wp = cq.Workplane("XY", origin=(x, y, -depth))
            if kind == "hammered":
                r = radius * (.91 + .09 * sin(phase))
                sphere = (r*r + depth*depth) / (2*depth)
                # Truncate just above the face so neighboring spheres never overlap.
                height = sphere - depth
                yield cq.Solid.makeSphere(sphere, (x, y, height), angleDegrees1=-90,
                                          angleDegrees2=degrees(asin((.04-height)/sphere)))
                continue
            if kind == "pebbled-leather":
                wp = wp.ellipse(.56 + .06 * cos(phase), .43 + .05 * sin(phase), phase * 37)
            elif kind == "stippled":
                wp = wp.circle(radius)
            elif kind in ("honeycomb", "knurled"):
                wp = wp.polygon(6 if kind == "honeycomb" else 4, radius * 2)
            else:
                angle = {"linen": 90 * ((i+j) % 2), "grain": phase * 37,
                         "woven": 46 * (-1)**(i+j)}[kind]
                wp = wp.slot2D(2 * radius, .64 if kind == "woven" else .48, angle)
            yield wp.extrude(depth + .25).val()


def full_face_tools(spec, scale, face, markings):
    """Keep contact land, corner features and the nested step wall intact.

    Query the very same solid tools used for counts, including merged glyphs.
    A bounding sphere around each surface detail avoids clipping small slivers.
    """
    nested = spec.face == "nested"
    extent = (6.75 if nested else 8.45) * scale - MARGIN
    plane = face_plane(face, 0, 0, HALF - (NESTED_INNER_DEPTH if nested else 0))
    bounds = [(tool, tool.BoundingBox()) for tool in markings]

    def clear(x, y, radius):
        point = plane.toWorldCoords((x / scale, y / scale, 0))
        gap = (MARGIN + radius) / scale
        for tool, box in bounds:
            if (box.xmin-gap <= point.x <= box.xmax+gap and
                    box.ymin-gap <= point.y <= box.ymax+gap and
                    box.zmin-gap <= point.z <= box.zmax+gap):
                if tool.distance(cq.Vertex.makeVertex(*point.toTuple())) < gap:
                    return False
        return True

    pattern = _grooves if spec.texture in ("satin", "fluted", "ripples", "wood-grain") else _tiles
    tools = list(pattern(spec.texture, extent, DEPTH[spec.strength], clear))
    if not tools:
        return None
    group = cq.Compound.makeCompound(tools)
    if scale != 1:
        group = group.scale(1 / scale)
    return group.moved(plane.location)
