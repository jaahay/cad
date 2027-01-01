"""Local edge and corner cutters. Dimensions use the 24 mm construction frame."""
from itertools import product
from math import sqrt

import cadquery as cq

from .parameters import HALF
from .geometry import CROWN_PROFILES


EDGES = {
    "rope": ("Rope", "Slanting grooves wind toward a smooth middle binding."),
    "pearls": ("Pearls", "Rounded beads sit inside a shallow channel."),
    "reeding": ("Reeding", "Short transverse grooves like a coin rim."),
    "saddle": ("Saddle", "Two long, shallow thumb rests."),
    "braid": ("Braid", "Alternating diagonal locks meet along the ridge."),
    "scales": ("Scales", "Curved lips point toward the ends."),
    "stitching": ("Stitching", "Short alternating diagonal stitches."),
    "bamboo": ("Bamboo", "Paired rings separate smooth lengths."),
    "fluting": ("Fluting", "Three fine hollows run lengthwise."),
    "chain": ("Chain", "Oval links joined by a crossbar."),
    "piping": ("Piping", "A rounded cord between two seams."),
}

CORNERS = {
    "cushions": ("Cushions", "A plump tip framed by three soft hollows."),
    "rosettes": ("Rosettes", "Three petal hollows around a smooth center."),
    "dimples": ("Dimples", "A single bowl at each tip."),
    "gemstones": ("Gemstones", "Three small polished facets around each point."),
    "pinches": ("Pinches", "Three folds draw the edges toward the tip."),
    "shells": ("Shells", "Fine rays fan out like a shell."),
    "stepped-caps": ("Stepped caps", "Two triangular terraces around a small peak."),
    "knots": ("Knots", "Three hooked strands turn around the tip."),
    "blossoms": ("Blossoms", "Six rounded petals around a central bead."),
}


def slot(x, y, length, width, angle, depth):
    return (cq.Workplane("XY", origin=(x, y, -depth)).slot2D(length, width, angle)
            .extrude(depth + 1).val())


def edge_tools(kind, scale):
    """One half-edge. Reserve |x| <= 3 for the rail and end before x=7."""
    depth = .34 / scale
    if kind in {"channels", "wide-channels", "soft-ridges"}:
        if kind == "soft-ridges":
            for y in (-.68, .68):
                yield slot(5.1, y, 3.8, .72, 0, depth+.08)
        else:
            wide = kind == "wide-channels"
            yield slot(5.1, 0, 3.8, 1.68 if wide else 1.05, 0, depth+(.26 if wide else 0))
    elif kind == "ribs":
        for x in (3.9, 6.2):
            yield slot(x, 0, 2.62, 1.06, 90, depth+.14)
    elif kind == "scallops":
        yield cq.Workplane("XY").sphere(2.4).val().translate((5.1, 0, 1.65))
    elif kind == "rope":
        for x in (4.27, 5.98):
            yield slot(x, 0, 3.05, .76, 64, depth+.15)
    elif kind == "pearls":
        bed = slot(5.1, 0, 3.65, 2.16, 0, depth)
        beads = [cq.Workplane("XY").sphere(.76).val().translate((x, 0, -.79))
                 for x in (4.31, 5.89)]
        yield bed.cut(*beads)
    elif kind == "reeding":
        for x in (3.66, 5.1, 6.54):
            yield slot(x, 0, 2.45, .72, 90, depth)
    elif kind == "saddle":
        # A large sphere intersects the edge in an elongated lens.
        radius = (1.78**2 + depth**2) / (2*depth)
        yield cq.Workplane("XY").sphere(radius).val().translate((5.1, 0, radius-depth))
    elif kind == "braid":
        for x, sign in ((3.83, 1), (5.1, -1), (6.37, 1)):
            yield slot(x, sign*.81, 1.62, .72, 62*sign, depth+.10)
    elif kind == "scales":
        for x in (3.75, 5.53):
            yield (cq.Workplane("XY", origin=(x, 0, -depth-.12)).moveTo(0, -1.25)
                   .threePointArc((.61, 0), (0, 1.25)).lineTo(.72, 1.25)
                   .threePointArc((1.33, 0), (.72, -1.25)).close().extrude(1.6).val())
    elif kind == "stitching":
        for x, angle in ((4.05, 33), (6.15, -33)):
            yield slot(x, 0, 1.38, .72, angle, depth)
    elif kind == "bamboo":
        for x in (4.35, 5.85):
            yield slot(x, 0, 3.4, .72, 90, depth+.22)
    elif kind == "fluting":
        for y in (-1.44, 0, 1.44):
            yield slot(5.1, y, 3.48, .72, 0, depth + .26*abs(y))
    elif kind == "chain":
        outer = slot(5.1, 0, 3.55, 2.25, 0, depth+.08)
        inner = slot(5.1, 0, 2.11, .81, 0, 1)
        yield outer.cut(inner).fuse(slot(5.1, 0, 3, .72, 90, depth+.08)).clean()
    elif kind == "piping":
        for y in (-.96, .96):
            yield slot(5.1, y, 3.66, .85, 0, depth+.18)
    else:
        raise ValueError(kind)


def half_edge(kind, scale, corner, *, compact=False):
    # The edge axis is local X. Keep the same central contact on all 12 edges.
    # Keep a smooth bridge between the last cut and the longest gathers.
    tools = list(edge_tools(kind, scale))
    if compact or corner not in ("plain", "pockets"):
        tools = [tool.scale(.84).translate((.63, 0, 0)) for tool in tools]
    return cq.Compound.makeCompound(tools)


def _barrel_drop(plane, x, y, sag):
    """Depth from a local tangent to the nearest of Barrel's three cylinders.

    Project along the cutter normal, solving the circle equation in each
    cyclic section. Subtract the roll-off already built into the tool.
    """
    point = plane.toWorldCoords((x, y, 0)).toTuple()
    normal = plane.zDir.toTuple()
    radius = CROWN_PROFILES["barrel"][1]
    depth = sag
    for i in range(3):
        j = (i+1) % 3
        u = abs(point[i]) + radius - HALF
        v = point[j]
        a = normal[i]**2 + normal[j]**2
        b = u * abs(normal[i]) + v * normal[j]
        c = u*u + v*v - radius*radius
        if c > 0 and b > 0:
            depth = max(depth, c / (b + sqrt(b*b-a*c)))
    return depth - sag


def _barrel_tools(tools, plane, radius):
    for tool in tools:
        x, y, _ = tool.Center().toTuple()
        sag = radius - sqrt(radius*radius - y*y)
        yield tool.translate((0, 0, -_barrel_drop(plane, x, y, sag)))


def cut_edges(body, kind, scale, radius, corner, *, cylindrical=False):
    # Stop before the rounded tip begins to roll away from the edge.
    half = half_edge(kind, scale, corner, compact=radius > 5)
    pair = cq.Compound.makeCompound([half, half.rotate((0, 0, 0), (0, 0, 1), 180)])
    cuts = []
    for axis in range(3):
        for a, b in product((-1, 1), repeat=2):
            direction = [0, 0, 0]
            direction[(axis+1)%3], direction[(axis+2)%3] = a, b
            normal = cq.Vector(*direction).normalized()
            center = normal.multiply((HALF-radius)*sqrt(2) + radius)
            along = tuple(int(i == axis) for i in range(3))
            plane = cq.Plane(center, along, normal)
            stamp = pair
            if cylindrical:
                stamp = cq.Compound.makeCompound(list(_barrel_tools(pair.Solids(), plane, radius)))
            cuts.append(stamp.moved(plane.location))
    return body.cut(*cuts)


def corner_tools(kind, scale, radius):
    """One corner in the tangent frame of its original spherical tip."""
    depth = .32 / scale

    def turn(tool, angle):
        return tool.rotate((0, 0, 0), (0, 0, 1), angle)

    def bowl(x, r, d):
        sag = radius - sqrt(radius**2 - x*x)
        return cq.Workplane("XY").sphere(r).val().translate((x, 0, r-d-sag))

    if kind == "pockets":
        for angle in range(0, 360, 120):
            yield turn(bowl(1.67, .88, depth+.12), angle)
    elif kind == "dimples":
        yield bowl(0, 1.76, depth+.12)
    elif kind == "shells":
        for angle in (-60, 0, 60):
            yield turn(slot(1.64, 0, 1.40, .64, 0, depth+.18), angle).translate((-.68, 0, 0))
        yield bowl(-1.13, .58, depth)
    elif kind == "stepped-caps":
        # Nested triangular rings leave a small undisturbed island.
        for outer, inner, d in ((2.55, 1.45, depth+.29), (1.45, .68, depth)):
            yield (cq.Workplane("XY", origin=(0, 0, -d)).polygon(3, outer*2)
                   .polygon(3, inner*2).extrude(d+1).val())
    elif kind == "blossoms":
        for angle in range(0, 360, 60):
            yield turn(bowl(1.73, .55, depth), angle)
    else:
        for angle in range(0, 360, 120):
            if kind == "cushions":
                tool = bowl(2.05, 1.46, depth-.08)
            elif kind == "rosettes":
                tool = (cq.Workplane("XY", origin=(1.27, 0, -depth-.32))
                        .ellipse(.87, .48).extrude(2).val())
            elif kind == "gemstones":
                # Intersect with three tilted planes. Keep the apex between them.
                tool = (cq.Workplane("XY", origin=(0, 0, -.20 / scale))
                        .circle(sqrt(2*radius*.20/scale - (.20/scale)**2) + .025).extrude(2).val()
                        .rotate((0, 0, -radius), (0, 1, -radius), min(34, 145/radius)))
            elif kind == "pinches":
                tool = (slot(1.52, 0, 1.78, .72, 0, depth)
                        .rotate((0, 0, 0), (0, 1, 0), 16))
            elif kind == "knots":
                tool = (cq.Workplane("XY", origin=(0, 0, -depth-.31))
                        .moveTo(.53, -.39).lineTo(1.33, -.39)
                        .threePointArc((2.04, .32), (1.33, 1.03))
                        .lineTo(.99, 1.03).lineTo(.99, .42).lineTo(1.33, .42)
                        .threePointArc((1.43, .32), (1.33, .22))
                        .lineTo(.53, .22).close().extrude(2).val())
            else:
                raise ValueError(kind)
            yield turn(tool, angle)


def cut_corners(body, kind, scale, radius, *, cylindrical=False):
    # X points down an adjoining edge. Threefold motifs share the other
    # two edge directions by rotation about the corner diagonal.
    tools = list(corner_tools(kind, scale, radius))
    stamp = tools[0] if len(tools) == 1 else cq.Compound.makeCompound(tools)
    if kind == "stepped-caps":
        stamp = tools[0].fuse(*tools[1:]).clean()
    distance = (HALF-radius)*sqrt(3) + radius
    cuts = []
    for signs in product((-1, 1), repeat=3):
        normal = cq.Vector(*signs).normalized()
        along = (-2*signs[0], signs[1], signs[2])
        plane = cq.Plane(normal.multiply(distance), along, normal)
        if cylindrical and kind in ("blossoms", "shells"):
            adjusted = []
            for tool in tools:
                x, y, _ = tool.Center().toTuple()
                sag = radius - sqrt(radius*radius - x*x - y*y)
                adjusted.append(tool.translate((0, 0, -_barrel_drop(plane, x, y, sag))))
            stamp = cq.Compound.makeCompound(adjusted)
        cuts.append(stamp.moved(plane.location))
    return body.cut(*cuts)
