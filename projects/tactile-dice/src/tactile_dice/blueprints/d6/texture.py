"""Recessed face detail. Pattern coordinates and clearances are physical mm."""
from math import asin, ceil, cos, degrees, exp, sin, sqrt

import cadquery as cq
from OCP.BRepAdaptor import BRepAdaptor_Surface

from . import patterns
from .fields import PANEL_FIELD, count_surface_plane
from .geometry import face_plane, face_point, surface_profile
from .parameters import CLEARANCE, HALF, FACE_VALUES

DEPTH = {"subtle": 0.14, "distinct": 0.22, "pronounced": 0.30}
MARGIN = 0.42


def _line_runs(kind, extent, clear, shift=0):
    """Clip flowing grooves into printable runs. Leave a gap at each marking."""
    pitch, width = {"satin": (1.05, .48), "fluted": (1.7, .88),
                    "ripples": (1.55, .52), "wood-grain": (1.45, .49), **patterns.LINES}[kind]
    bend = {"ripples": .33, "wood-grain": .34, "sandstone": .23}.get(kind, 0)
    n = int((extent - width / 2 - bend) / pitch)
    span = extent - width / 2
    steps = ceil(2 * span / .24)
    for row in range(-n, n + 1):
        run = []
        for i in range(steps + 2):
            x = -span + i * (2 * span / steps)
            y = (row + shift) * pitch
            if kind == "ripples":
                y += bend * sin(1.25 * x)
            elif kind == "sandstone":
                y += .18*sin(.54*x + .28*row) + .05*cos(1.23*x - .6*row)
            elif kind == "wood-grain":
                # Bend adjacent grain lines around an off-center whorl.
                y += .17 * sin(.82 * x + row * .65) + .12 * cos(.48 * x - row * .46)
                y += (.68 if row >= 1 else -.68) * exp(-((x-2.5)/1.8)**2 - ((row-.5)/2)**2)
            # Every point between samples lies within another 0.14 mm.
            if i <= steps and abs(y) + width/2 <= extent and clear(x, y, width / 2 + .14):
                run.append((x, y))
            else:
                if len(run) >= 5:
                    yield run, width, bend
                run = []


def _grooves(kind, extent, depth, clear):
    runs = list(_line_runs(kind, extent, clear))
    if len(runs) < 2:
        runs = max((runs, list(_line_runs(kind, extent, clear, .5)),
                    list(_line_runs(kind, extent, clear, -.5))), key=len)
    for points, width, bend in runs:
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


# Pitch and enclosing radius in mm. The radius includes the entire relief,
# including the surrounding channel of a raised cell.
CELLS = {
    **patterns.CELLS,
    "woven": (2.58, 1.04), "grain": (1.52, .53), "hammered": (1.94, .72),
    "linen": (2.12, .84), "pebbled-leather": (2.68, 1.08),
    "honeycomb": (2.12, .82), "knurled": (2.48, 1.02), "stippled": (1.30, .32),
}


def _layout(kind, extent, clear):
    """Try translated lattices on crowded faces before compacting the cell."""
    pitch, radius = CELLS[kind]
    stagger = kind in patterns.STAGGER or kind in ("honeycomb", "pebbled-leather", "hammered", "knurled")
    best = []
    # Finally try the clear land at the axes, between four corner pips.
    for factor, at_rim in ((1., False), (.86, False), (.86, True)):
        r = radius * factor
        step = max(extent - r if at_rim else pitch * factor, 2*r + .42)
        dx = step * sqrt(3) / 2 if stagger and not at_rim else step
        n = ceil(extent / dx)
        for sx, sy in ((0, 0), (.5, 0), (0, .5), (.5, .5)):
            cells = []
            for j in range(-n, n + 1):
                for i in range(-n, n + 1):
                    x = dx * (i + sx)
                    y = step * (j + sy + (.5 if stagger and i % 2 else 0))
                    if kind in ("scales", "waves", "clouds"):
                        x, y = y, x
                    if max(abs(x), abs(y)) + r <= extent and clear(x, y, r):
                        cells.append((x, y, i, j, r))
            if len(cells) > len(best):
                best = cells
            if len(best) >= 4:
                return best
        if len(best) >= 2:
            return best
    return best


def _knurl(kind, extent, depth, clear):
    """Join diagonal runs at safe crossings, leaving raised diamonds between."""
    width = .46
    best = set()
    for pitch in (1.38, 1.12):
        delta = pitch / sqrt(2)
        reach = (pitch + width) / 2
        n = int((extent - reach) / delta)
        for parity in (0, 1):
            nodes = {(i, j) for i in range(-n, n+1) for j in range(-n, n+1)
                     if (i+j) % 2 == parity and clear(i*delta, j*delta, reach)}
            if len(nodes) > len(best):
                best = nodes
        if best:
            break
    if not best:
        yield from _tiles(kind, extent, depth, clear)
        return
    # Every point in a stroke is within reach of its nearest crossing.
    # Form two sets of parallel strokes, then intersect them only once.
    strokes = []
    for sign in (-1, 1):
        for i, j in sorted(best):
            if (i-1, j-sign) in best:
                continue
            count = 1
            while (i+count, j+sign*count) in best:
                count += 1
            mid = (count-1)/2
            plane = cq.Workplane("XY", origin=((i+mid)*delta, (j+sign*mid)*delta, -depth))
            strokes.append(plane.slot2D(count*pitch + width, width, sign*45)
                           .extrude(depth + .25).val())
    yield strokes[0].fuse(*strokes[1:]).clean()


def _tiles(kind, extent, depth, clear):
    for x, y, i, j, radius in _layout(kind, extent, clear):
        phase = 7*i + 13*j
        wp = cq.Workplane("XY", origin=(x, y, -depth))
        if kind == "hammered":
            r = radius * (.91 + .09 * sin(phase))
            sphere = (r*r + depth*depth) / (2*depth)
            height = sphere - depth
            yield cq.Solid.makeSphere(sphere, (x, y, height), angleDegrees1=-90,
                                      angleDegrees2=degrees(asin((.04-height)/sphere)))
            continue
        if kind == "pebbled-leather":
            # Leave the rounded center at the original surface, recessed around it.
            a, b = radius, radius * (.87 + .08 * sin(phase))
            wp = wp.ellipse(a, b, phase * 37).ellipse(a-.44, b-.44, phase * 37)
        elif kind == "stippled":
            wp = wp.circle(radius)
        elif kind == "honeycomb":
            wp = wp.polygon(6, radius * 2)
        elif kind == "knurled":
            # Two pairs of diagonal channels enclose a raised diamond.
            wp = wp.polygon(4, radius * 2).polygon(4, 2*(radius - .42 * sqrt(2)))
        elif kind in ("linen", "woven"):
            # Alternate the warp and weft at each crossing. Linen has two
            # fine threads, while woven leaves a broad ribbon between cuts.
            wide = kind == "woven"
            offset = (.59 if wide else .44) * radius / CELLS[kind][1]
            width = .46 if wide else .40
            offset = max(offset, (width + .40)/2)
            along = (i+j) % 2 == 0
            length = 2*(sqrt((radius-width/2)**2 - offset**2) + width/2)
            points = [(0, -offset), (0, offset)] if along else [(-offset, 0), (offset, 0)]
            wp = wp.pushPoints(points).slot2D(length, width, 0 if along else 90)
        else:
            wp = wp.slot2D(2*radius, .48, phase*37)
        yield from wp.extrude(depth + .25, combine=False).vals()


def _clearance(plane, scale, markings, *, surface=None, face=None):
    """Measure clearance at the skin, using analytic distances for round pips."""
    spheres, other = [], []
    for tool in markings:
        faces = tool.Faces()
        if len(faces) == 1 and faces[0].geomType() == "SPHERE":
            sphere = BRepAdaptor_Surface(faces[0].wrapped).Sphere()
            center = plane.toLocalCoords(cq.Vector(*sphere.Location().Coord()))
            spheres.append((center.x, center.y, center.z, sphere.Radius()))
        else:
            other.append((tool, tool.BoundingBox()))

    def clear(x, y, radius):
        u, v = x / scale, y / scale
        gap = (MARGIN + radius) / scale
        z = 0.
        if surface:
            # Keep the crown apex available for face-down contact. The relief
            # stays below the surface and never adds a new high point.
            if surface.radius and x*x + y*y < (radius + MARGIN)**2:
                return False
            z = surface.sample(face, u, v)[0] - HALF
            # Bound rise over a cell, including a crossing onto the fillet.
            gap += min(-z, radius / scale)
        for cx, cy, cz, r in spheres:
            if (u-cx)**2 + (v-cy)**2 + (z-cz)**2 < (r+gap)**2:
                return False
        if not other:
            return True
        point = plane.toWorldCoords((u, v, z))
        vertex = None
        for tool, box in other:
            if (box.xmin-gap <= point.x <= box.xmax+gap and
                    box.ymin-gap <= point.y <= box.ymax+gap and
                    box.zmin-gap <= point.z <= box.zmax+gap):
                if vertex is None:
                    vertex = cq.Vertex.makeVertex(*point.toTuple())
                if tool.distance(vertex) < gap:
                    return False
        return True
    return clear


class TextureFitError(ValueError):
    """The selected marks leave no printable space for the requested pattern."""


def cup_on_surface(surface, face, u, v, radius, depth):
    """Place a spherical cup on the local normal. Limit its cap above the skin."""
    plane = face_plane(face, 0, 0, HALF)
    if plane.yDir.dot(cq.Vector(*face_point(face, 0, 1, 0))) < 0:
        v = -v
    local = surface.plane(face, u, v)
    sphere = (radius**2 + depth**2) / (2*depth)
    height = sphere - depth
    cap = cq.Solid.makeSphere(sphere, (0, 0, height), angleDegrees1=-90,
                              angleDegrees2=degrees(asin((.04-height)/sphere)))
    return cap.moved(local.location)


def _compact_tools(kind, extent, depth, scale, plane, markings, surface, core, face):
    """Fit complete narrow repeats into gaps between marks on a crowded face.

    A circular envelope rejects long, thin strokes beside a glyph. Check the
    actual solids instead. Keep widths and depth in physical millimetres.
    """
    stroke = 3*scale if surface else depth
    floor = cq.Workplane("XY", origin=(0, 0, -stroke))
    if kind in ("woven", "linen"):
        # Keep both sides of a ribbon. Adjacent sides turn warp into weft.
        offset, width = (.48, .44) if kind == "woven" else (.41, .40)
        repeat = (floor.pushPoints([(-offset, 0), (offset, 0)])
                  .slot2D(.78, width, 90).extrude(stroke+.25, combine=False))
        repeat = cq.Compound.makeCompound(repeat.vals())
    elif kind == "topographic":
        # A short section of the outer contour of the group. The arc centre
        # stays at the group origin even when only one side is available.
        angle = .72 / extent
        outer, inner = extent, extent - .44
        def end(r, side):
            return side*r*sin(angle), r*cos(angle)
        repeat = (floor.moveTo(*end(outer, -1)).threePointArc((0, outer), end(outer, 1))
                  .lineTo(*end(inner, 1)).threePointArc((0, inner), end(inner, -1))
                  .close().extrude(stroke+.25).val())
    elif kind == "ripples":
        repeat = (floor.moveTo(-.75, -.29).threePointArc((0, -.12), (.75, -.29))
                  .lineTo(.75, .17).threePointArc((0, .34), (-.75, .17))
                  .close().extrude(stroke+.25).val())
    elif kind in patterns.OPTIONS:
        row = list(patterns.border(kind, 1., stroke))
        repeat = row[len(row)//2]
    elif kind in ("grain", "satin", "fluted"):
        length, width, angle = {
            "grain": (.86, .44, 35), "satin": (1.66, .44, 0), "fluted": (1.68, .76, 0),
        }[kind]
        repeat = floor.slot2D(length, width, angle).extrude(stroke+.25).val()
    elif kind == "hammered":
        r = .38
        sphere = (r*r + depth*depth) / (2*depth)
        height = sphere - depth
        repeat = cq.Solid.makeSphere(sphere, (0, 0, height), angleDegrees1=-90,
                                      angleDegrees2=degrees(asin((.02-height)/sphere)))
    else:
        row = patterns.small_border(kind, 1., stroke)
        repeat = row[len(row)//2]
    box = repeat.BoundingBox()
    contour = kind == "topographic"
    radius = 0 if contour else extent - max(abs(box.ymin), abs(box.ymax))
    step = box.xlen + MARGIN
    if surface and kind != "hammered" and core is None:
        core = surface.solid(depth / scale)
    accepted = []
    for turn in range(4):
        for i in ((0,) if contour else (0, -1, 1, -2, 2)):
            if not contour and abs(i)*step + max(abs(box.xmin), abs(box.xmax)) + MARGIN > radius:
                continue
            if surface and kind == "hammered":
                x, y = i*step, radius
                for _ in range(turn):
                    x, y = -y, x
                tool = cup_on_surface(surface, face, x/scale, y/scale, r/scale, depth/scale)
            else:
                tool = repeat.translate((i*step, radius, 0)).rotate(
                    (0, 0, 0), (0, 0, 1), 90*turn).scale(1/scale).moved(plane.location)
            if all(tool.distance(mark)*scale >= CLEARANCE for mark in markings):
                accepted.append(tool)
    if accepted:
        result = cq.Compound.makeCompound(accepted)
        return result.cut(core) if surface and kind != "hammered" else result
    return None


def full_face_tools(spec, scale, face, markings, *, core=None, anchors=None):
    """Keep contact land, corner features and the nested step wall intact.

    Query the very same solid tools used for counts, including merged glyphs.
    A bounding sphere around each surface detail avoids clipping small slivers.
    """
    surface = surface_profile(spec.base, scale)
    # Inscribe the count field inside the rounded or clipped corners.
    extent = (PANEL_FIELD if spec.face != "plain" else 8.45) * scale - MARGIN
    plane = count_surface_plane(spec, face, 0, 0)
    clear = _clearance(plane, scale, markings, surface=surface, face=face)
    if spec.texture == "knurled":
        pattern = _knurl
    elif spec.texture in CELLS:
        pattern = _tiles
    else:
        pattern = _grooves
    depth = DEPTH[spec.strength]
    if surface and spec.texture == "hammered":
        cups = [cup_on_surface(surface, face, x/scale, y/scale,
                               r*(.91 + .09*sin(7*i + 13*j))/scale, depth/scale)
                for x, y, i, j, r in _layout(spec.texture, extent, clear)]
        if cups:
            return cq.Compound.makeCompound(cups)
    # Project through the shoulder, then trim against the concentric inner
    # solid. A 3 mm stroke in the construction frame spans the deepest rolloff.
    stroke = 3 * scale if surface else depth
    if surface and spec.texture == "hammered":
        tools = []
    elif spec.texture == "topographic":
        centers = [plane.toLocalCoords(point) for point in (anchors if anchors is not None else
                       [tool.Center() for tool in markings])]
        origins = [(p.x*scale, p.y*scale) for p in centers] or [(0., 0.)]
        # Try closer rings first. If the space between neighbouring marks
        # is too narrow, trace the group while still clearing every cutter.
        for pitch, anchors in ((1.15, origins), (.95, origins), (1.15, [(0., 0.)])):
            tools = list(patterns.contours(extent, stroke, clear, anchors, pitch))
            if tools:
                break
    elif spec.texture in patterns.CELLS:
        cells = _layout(spec.texture, extent, clear)
        tools = list(patterns.repeats(spec.texture, cells, stroke))
    else:
        tools = list(pattern(spec.texture, extent, stroke, clear))
    if not tools:
        compact = _compact_tools(spec.texture, extent, depth, scale, plane, markings, surface, core, face)
        if compact is not None:
            return compact
        name = spec.texture.replace("-", " ")
        raise TextureFitError(
            f"No safe room for {name} on the {FACE_VALUES[face]} face. "
            "Try Around the edges or a larger die."
        )
    group = cq.Compound.makeCompound(tools)
    if scale != 1:
        group = group.scale(1 / scale)
    group = group.moved(plane.location)
    if surface:
        if core is None:
            core = surface.solid(depth / scale)
        group = group.cut(core)
    return group
