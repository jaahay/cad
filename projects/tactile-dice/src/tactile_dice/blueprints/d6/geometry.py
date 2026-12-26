"""Geometric primitives for the tactile d6."""

import cadquery as cq
import math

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


def chamfered_cube(chamfer: float) -> cq.Shape:
    return wp_solid(cq.Workplane("XY").box(SIZE, SIZE, SIZE).edges().chamfer(chamfer))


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


def apply_edge_channels(body: cq.Shape) -> cq.Shape:
    for axis in ("X", "Y", "Z"):
        for pos in (-7.8, 7.8):
            body = body.cut(ring_cutter(axis, pos, width=1.35, depth=0.55))
    return body


def apply_corner_pockets(body: cq.Shape) -> cq.Shape:
    radius = 3.1
    center = HALF + 1.15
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
    points = []

    for i in range(64):
        t = 2.0 * math.pi * i / 64

        if motif == "heart":
            x = 1.8 * math.sin(t) ** 3
            y = 0.11 * (
                13 * math.cos(t)
                - 5 * math.cos(2 * t)
                - 2 * math.cos(3 * t)
                - math.cos(4 * t)
                + 1.5
            )
        elif motif == "flower":
            radius = 1.45 + 0.38 * math.cos(5 * t)
            x = radius * math.cos(t)
            y = radius * math.sin(t)
        elif motif == "star":
            # Five rounded tips; the second harmonic narrows the tips
            # relative to the softer, wider flower petals.
            radius = 1.37 + 0.42 * math.cos(5 * t) + 0.12 * math.cos(10 * t)
            x = radius * math.sin(t)
            y = radius * math.cos(t)
        elif motif == "bean":
            # One smooth kidney outline, without internal dimples or holes.
            x = 1.75 * math.cos(t)
            y = 1.05 * math.sin(t) + 0.66 * math.cos(2 * t) + 0.20
        elif motif == "shell":
            # A narrow rounded hinge and broad, shallow-scalloped fan.
            # No separate ribs or decorative islands.
            s = math.sin(t)
            x = (1.30 + 0.52 * s) * math.cos(t)
            y = 1.55 * s + 0.13 * max(0.0, s) ** 2 * math.cos(5 * x)
        elif motif == "reed":
            # A quiet bamboo-like stem with rounded ends and a gentle waist.
            s = math.sin(t)
            x = 0.76 * math.cos(t) * (1.0 + 0.9 * s ** 2)
            y = 1.85 * s
        elif motif == "leaf":
            c = math.cos(t)
            x = 1.10 * c * (0.35 + 0.65 * c ** 2)
            y = 1.82 * math.sin(t)
        elif motif == "droplet":
            s = math.sin(t)
            x = (1.20 - 0.45 * s) * math.cos(t)
            y = 1.75 * s
        elif motif == "diamond":
            c, s = math.cos(t), math.sin(t)
            x = 1.65 * c * (0.35 + 0.65 * abs(c))
            y = 1.65 * s * (0.35 + 0.65 * abs(s))
        elif motif == "fish":
            # A wide body, connected tail and no separate eye or scales.
            c = math.cos(t)
            waist = 0.50 * math.exp(-((c - 0.48) / 0.22) ** 2)
            tail = 0.90 * math.exp(-((c - 0.92) / 0.24) ** 2)
            x = 1.80 * c
            y = math.sin(t) * (1.03 - waist + tail)
        elif motif == "acorn":
            s = math.sin(t)
            shoulder = 0.24 * math.exp(-((s - 0.4) / 0.22) ** 2)
            x = (1.20 + 0.35 * s + shoulder) * math.cos(t)
            y = 1.68 * s
        elif motif == "cloud":
            s = math.sin(t)
            x = 1.78 * math.cos(t)
            y = 1.03 * s + 0.26 * max(0.0, s) * math.cos(4.7 * x)
        elif motif == "crescent":
            # Open concavity at the right, rather than an enclosed void.
            x = 1.15 * math.cos(t) - 0.80 * math.cos(2 * t) + 0.40
            y = 1.75 * math.sin(t)
        else:
            raise ValueError(f"Unknown motif: {motif}")

        points.append((x, y))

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
