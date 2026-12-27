"""Geometric primitives for the tactile d6."""

import cadquery as cq

from .motifs import motif_outline
from .parameters import (
    BUBBLE_HEIGHT,
    BUBBLE_RADIUS,
    BUTTON_EMBED,
    BUTTON_HEIGHT,
    BUTTON_RADIUS,
    HALF,
    NESTED_INNER_DEPTH,
    NESTED_INNER_PANEL,
    NESTED_OUTER_DEPTH,
    NESTED_OUTER_PANEL,
    PAW_PAD_HEIGHT,
    PAW_PAD_RADIUS,
    PAW_TOE_HEIGHT,
    PAW_TOE_OFFSETS,
    PAW_TOE_RADIUS,
    PIP_DEPTH,
    PIP_SPHERE_RADIUS,
    SIZE,
)


FACES = ("+Z", "-Z", "+Y", "-Y", "+X", "-X")


def wp_solid(workplane: cq.Workplane) -> cq.Shape:
    return workplane.val()


def rounded_cube(radius: float, *, size: float = SIZE) -> cq.Shape:
    return wp_solid(cq.Workplane("XY").box(size, size, size).edges().fillet(radius))


def faceted_cube(bevel: float = 2.4, rise: float = 0.4) -> cq.Shape:
    """A crisp bevel-like outline with convex edge bands rather than flats.

    The circular arcs bow outward by rise at the midpoint of each former
    chamfer. Intersect three orthogonal copies of the profile, then use a
    rounded cube to soften the triple intersections at the eight corners.
    The flat counting faces remain; there is no diagonal planar resting face.
    """
    h = HALF
    land = h - bevel
    diagonal = (h + land) / 2 + rise / 2**0.5
    profile = wp_solid(
        cq.Workplane("XY")
        .moveTo(-land, -h)
        .lineTo(land, -h)
        .threePointArc((diagonal, -diagonal), (h, -land))
        .lineTo(h, land)
        .threePointArc((diagonal, diagonal), (land, h))
        .lineTo(-land, h)
        .threePointArc((-diagonal, diagonal), (-h, land))
        .lineTo(-h, -land)
        .threePointArc((-diagonal, -diagonal), (-land, -h))
        .close()
        .extrude(HALF + 1.0, both=True)
    )
    body = rounded_cube(bevel + 0.3)
    for tool in (
        profile,
        profile.rotate((0, 0, 0), (1, 0, 0), 90),
        profile.rotate((0, 0, 0), (0, 1, 0), 90),
    ):
        body = body.intersect(tool)
    return body


def box_shape(x: float, y: float, z: float, translation=(0, 0, 0)) -> cq.Shape:
    return wp_solid(cq.Workplane("XY").box(x, y, z).translate(translation))


def face_point(face: str, u: float, v: float, distance: float) -> tuple[float, float, float]:
    """Map face-local coordinates to the established d6 orientation."""
    if face == "+Z":
        return (u, v, distance)
    if face == "-Z":
        return (u, -v, -distance)
    if face == "+Y":
        return (u, distance, v)
    if face == "-Y":
        return (-u, -distance, v)
    if face == "+X":
        return (distance, -u, v)
    if face == "-X":
        return (-distance, u, v)
    raise ValueError(face)


def face_normal(face: str) -> tuple[float, float, float]:
    normals = {
        "+Z": (0.0, 0.0, 1.0),
        "-Z": (0.0, 0.0, -1.0),
        "+Y": (0.0, 1.0, 0.0),
        "-Y": (0.0, -1.0, 0.0),
        "+X": (1.0, 0.0, 0.0),
        "-X": (-1.0, 0.0, 0.0),
    }
    try:
        return normals[face]
    except KeyError as exc:
        raise ValueError(face) from exc


def crowned_cube(edge_radius: float, crown_radius: float, *, cylindrical: bool = False) -> cq.Shape:
    """Round edges, then give each nominal face a shallow convex crown.

    Spherical crowns curve in both face directions. Cylindrical ones curve
    across only one tangent axis, with the same cyclic orientation on all
    six faces. The crown is tangent at the nominal face center, keeping the
    24 mm body envelope and conventional pip locations.
    """
    body = rounded_cube(edge_radius)
    for face in FACES:
        center = face_point(face, 0.0, 0.0, HALF - crown_radius)
        if cylindrical:
            axis = {
                "X": (0.0, 0.0, 1.0),
                "Y": (1.0, 0.0, 0.0),
                "Z": (0.0, 1.0, 0.0),
            }[face[-1]]
            origin = tuple(c - a * (HALF + 1.0) for c, a in zip(center, axis))
            crown = cq.Solid.makeCylinder(
                crown_radius, SIZE + 2.0, cq.Vector(*origin), cq.Vector(*axis),
            )
        else:
            crown = wp_solid(cq.Workplane("XY").sphere(crown_radius).translate(center))
        body = body.intersect(crown)
    return body


def ring_cutter(axis: str, pos: float, width: float, depth: float) -> cq.Shape:
    """Create a rectangular ring that cuts only the outer skin of a die."""
    outer_size = SIZE + 2.0
    inner_size = SIZE - 2.0 * depth
    if axis == "Z":
        outer = box_shape(outer_size, outer_size, width, (0, 0, pos))
        inner = box_shape(inner_size, inner_size, width + 2.0, (0, 0, pos))
    elif axis == "Y":
        outer = box_shape(outer_size, width, outer_size, (0, pos, 0))
        inner = box_shape(inner_size, width + 2.0, inner_size, (0, pos, 0))
    elif axis == "X":
        outer = box_shape(width, outer_size, outer_size, (pos, 0, 0))
        inner = box_shape(width + 2.0, inner_size, inner_size, (pos, 0, 0))
    else:
        raise ValueError(axis)
    return outer.cut(inner)


def apply_edge_channels(
    body: cq.Shape, *, offsets: tuple[float, ...] = (7.8,),
    width: float = 1.35, depth: float = 0.55,
) -> cq.Shape:
    for axis in ("X", "Y", "Z"):
        for offset in offsets:
            for pos in (-offset, offset):
                body = body.cut(ring_cutter(axis, pos, width=width, depth=depth))
    return body


def edge_feature_centers(positions: tuple[float, ...]):
    """Generate symmetric feature locations along the twelve physical edges."""
    for axis in range(3):
        transverse = [i for i in range(3) if i != axis]
        for first in (-1, 1):
            for second in (-1, 1):
                for position in positions:
                    center = [0.0, 0.0, 0.0]
                    center[axis] = position
                    center[transverse[0]] = first * HALF
                    center[transverse[1]] = second * HALF
                    yield axis, tuple(center)


def apply_edge_scallops(body: cq.Shape) -> cq.Shape:
    """Pair of smooth edge scoops, leaving the center of every edge intact."""
    cutters = [
        wp_solid(cq.Workplane("XY").sphere(2.4).translate(center))
        for _, center in edge_feature_centers((-5.2, 5.2))
    ]
    return body.cut(*cutters)


def apply_edge_ribs(body: cq.Shape) -> cq.Shape:
    """Rounded interrupted nicks leave finger-tracking ribs on the body edge."""
    cutters = []
    for axis, center in edge_feature_centers((-6.8, -3.8, 3.8, 6.8)):
        dimensions = [4.6, 4.6, 4.6]
        dimensions[axis] = 1.1
        cutter = wp_solid(
            cq.Workplane("XY").box(*dimensions).edges().fillet(0.22).translate(center)
        )
        cutters.append(cutter)
    return body.cut(*cutters)


def apply_corner_pockets(body: cq.Shape) -> cq.Shape:
    radius = 3.1
    # The old center at HALF + 1.15 missed Balanced entirely. A shallow
    # intersection at all eight corners removes material without touching
    # the midpoint of any physical edge or the count-bearing face centers.
    center = HALF + 0.1
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                sphere = wp_solid(
                    cq.Workplane("XY")
                    .sphere(radius)
                    .translate((sx * center, sy * center, sz * center))
                )
                body = body.cut(sphere)
    return body


def face_panel_cutter(face: str, size: float, depth: float) -> cq.Shape:
    """Cut a shallow square panel inward from one nominal face."""
    extra = 1.0
    span = depth + extra
    center_distance = HALF + (extra - depth) / 2.0
    center = face_point(face, 0.0, 0.0, center_distance)

    if face.endswith("Z"):
        return box_shape(size, size, span, center)
    if face.endswith("Y"):
        return box_shape(size, span, size, center)
    if face.endswith("X"):
        return box_shape(span, size, size, center)
    raise ValueError(face)


def apply_nested_steps(body: cq.Shape) -> cq.Shape:
    for face in FACES:
        body = body.cut(face_panel_cutter(face, NESTED_OUTER_PANEL, NESTED_OUTER_DEPTH))
        body = body.cut(face_panel_cutter(face, NESTED_INNER_PANEL, NESTED_INNER_DEPTH))
    return body


def pip_sphere(
    face: str,
    u: float,
    v: float,
    depth: float = PIP_DEPTH,
    *, size: float = SIZE, radius: float = PIP_SPHERE_RADIUS,
) -> cq.Shape:
    distance = size / 2 + radius - depth
    center = face_point(face, u, v, distance)
    return wp_solid(cq.Workplane("XY").sphere(radius).translate(center))


def raised_sphere(
    face: str,
    u: float,
    v: float,
    radius: float,
    height: float,
) -> cq.Shape:
    distance = HALF - radius + height
    center = face_point(face, u, v, distance)
    return wp_solid(cq.Workplane("XY").sphere(radius).translate(center))


def bubble_sphere(
    face: str,
    u: float,
    v: float,
    height: float = BUBBLE_HEIGHT,
) -> cq.Shape:
    return raised_sphere(face, u, v, BUBBLE_RADIUS, height)


def paw_mark(
    face: str,
    u: float,
    v: float,
    pad_height: float = PAW_PAD_HEIGHT,
    toe_height: float = PAW_TOE_HEIGHT,
) -> cq.Shape:
    """Create one connected raised paw: a broad pad with four toe lobes."""
    mark = raised_sphere(face, u, v, PAW_PAD_RADIUS, pad_height)
    for offset_u, offset_v in PAW_TOE_OFFSETS:
        toe = raised_sphere(
            face,
            u + offset_u,
            v + offset_v,
            PAW_TOE_RADIUS,
            toe_height,
        )
        mark = mark.fuse(toe)
    return mark


def button_cylinder(
    face: str,
    u: float,
    v: float,
    height: float = BUTTON_HEIGHT,
) -> cq.Shape:
    origin = face_point(face, u, v, HALF - BUTTON_EMBED)
    normal = face_normal(face)
    return cq.Solid.makeCylinder(
        BUTTON_RADIUS,
        BUTTON_EMBED + height,
        cq.Vector(*origin),
        cq.Vector(*normal),
    )

def motif_mark(
    face: str,
    u: float,
    v: float,
    motif: str,
    relief: float,
    recessed: bool = False,
) -> cq.Shape:
    """Build one hole-free count mark from a continuous, rounded outline."""
    points = list(motif_outline(motif))

    embed = 1.2

    if recessed:
        distance = HALF - relief
        thickness = relief + 1.0
    else:
        distance = HALF - embed
        thickness = embed + relief

    plane = cq.Plane(
        origin=face_point(face, u, v, distance),
        xDir=face_point(face, 1.0, 0.0, 0.0),
        normal=face_normal(face),
    )

    # Preserve the established face-local orientation.
    vertical = cq.Vector(
        *face_point(face, 0.0, 1.0, 0.0)
    )

    if plane.yDir.dot(vertical) < 0:
        points = [(x, -y) for x, y in points]

    return wp_solid(
        cq.Workplane(plane)
        .spline(points, periodic=True)
        .close()
        .extrude(thickness)
    )
