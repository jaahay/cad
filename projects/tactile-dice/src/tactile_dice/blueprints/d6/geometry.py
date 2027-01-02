"""Geometric primitives for the tactile d6."""

from dataclasses import dataclass
from functools import lru_cache
from math import sqrt

import cadquery as cq

from .motifs import motif_outline
from .parameters import (
    HALF,
    NESTED_INNER_DEPTH,
    NESTED_INNER_PANEL,
    NESTED_OUTER_DEPTH,
    NESTED_OUTER_PANEL,
    POCKET_POSITION, POCKET_RADIUS,
    SIZE,
)


FACES = ("+Z", "-Z", "+Y", "-Y", "+X", "-X")
CROWN_CYLINDER_AXES = {
    "X": (0.0, 0.0, 1.0),
    "Y": (1.0, 0.0, 0.0),
    "Z": (0.0, 1.0, 0.0),
}


def wp_solid(workplane: cq.Workplane) -> cq.Shape:
    return workplane.val()


def rounded_cube(radius: float, *, size: float = SIZE) -> cq.Shape:
    return wp_solid(cq.Workplane("XY").box(size, size, size).edges().fillet(radius))


BALANCED_RADIUS = 3.0
FACET_BEVEL = 2.4
FACET_RISE = .4
FACET_ROUNDING = .3


def faceted_cube(bevel: float = FACET_BEVEL, rise: float = FACET_RISE) -> cq.Shape:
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
    body = rounded_cube(bevel + FACET_ROUNDING)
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


def face_plane(
    face: str, u: float, v: float, distance: float,
    normal: cq.Vector | None = None,
) -> cq.Plane:
    """Place a face-local frame, projecting its horizontal axis onto the tangent."""
    z_dir = cq.Vector(*face_normal(face)) if normal is None else normal.normalized()
    x_dir = cq.Vector(*face_point(face, 1.0, 0.0, 0.0))
    x_dir = (x_dir - z_dir.multiply(x_dir.dot(z_dir))).normalized()
    return cq.Plane(
        origin=face_point(face, u, v, distance), xDir=x_dir, normal=z_dir,
    )


def crowned_cube(edge_radius: float, crown_radius: float, *,
                 cylindrical: bool = False, inset: float = 0) -> cq.Shape:
    """Round edges, then give each nominal face a shallow convex crown.

    Spherical crowns curve in both face directions. Cylindrical ones curve
    across only one tangent axis, with the same cyclic orientation on all
    six faces. The crown is tangent at the nominal face center, keeping the
    24 mm body envelope and conventional pip locations.
    """
    # A concentric inner surface limits texture depth even across the fillet.
    body = rounded_cube(edge_radius - inset, size=SIZE - 2*inset)
    if not cylindrical:
        # A sphere tangent to a flat face can yield an empty intersection.
        # Extend stock through each tangent point, entirely within the flat
        # land. The six crowns remove all of it, preserving the exact fillet.
        width = HALF - edge_radius
        body = body.fuse(*(box_shape(width, width, 1).moved(
            face_plane(face, 0, 0, HALF - inset).location) for face in FACES))
    for face in FACES:
        center = face_point(face, 0.0, 0.0, HALF - crown_radius)
        if cylindrical:
            axis = CROWN_CYLINDER_AXES[face[-1]]
            origin = tuple(c - a * (HALF + 1.0) for c, a in zip(center, axis))
            crown = cq.Solid.makeCylinder(
                crown_radius - inset, SIZE + 2.0, cq.Vector(*origin), cq.Vector(*axis),
            )
        else:
            # Keep the sphere's poles and longitude seam outside the face.
            frame = cq.Plane(center, xDir=-cq.Vector(*face_normal(face)),
                             normal=face_point(face, 1, 0, 0))
            crown = cq.Solid.makeSphere(crown_radius - inset, angleDegrees1=-90).moved(frame.location)
        body = body.intersect(crown)
    return body


# Share crown geometry between body construction and count-center placement.
CROWN_PROFILES = {
    "pillow": (4.2, 100.0, False),
    "pebble": (6.6, 88.0, False),
    "barrel": (2.8, 65.0, True),
}


@dataclass(frozen=True)
class FaceProfile:
    """Unscaled, shared surface and parallel engraving limit for all six faces."""

    fillet: float
    radius: float | None = None
    cylindrical: bool = False

    def solid(self, inset=0):
        if self.radius is None:
            return rounded_cube(self.fillet - inset, size=SIZE - 2*inset)
        return crowned_cube(self.fillet, self.radius, cylindrical=self.cylindrical, inset=inset)

    def sample(self, face, u, v):
        """Height and outward normal of the lower of the crown and rounded box."""
        land = HALF - self.fillet
        du = u - max(-land, min(land, u))
        dv = v - max(-land, min(land, v))
        height = sqrt(self.fillet**2 - du**2 - dv**2)
        z = land + height
        normal = cq.Vector(*face_point(face, du, dv, height))
        if self.radius is not None:
            radial = cq.Vector(*face_point(face, u, v, 0))
            if self.cylindrical:
                axis = cq.Vector(*CROWN_CYLINDER_AXES[face[-1]])
                radial = radial - axis.multiply(radial.dot(axis))
            axial = sqrt(self.radius**2 - radial.dot(radial))
            crown = HALF - self.radius + axial
            if crown < z:
                return crown, radial + cq.Vector(*face_normal(face)).multiply(axial)
        return z, normal

    def plane(self, face, u, v):
        height, normal = self.sample(face, u, v)
        return face_plane(face, u, v, height, normal)


def surface_profile(base, scale):
    if base == "mochi":
        from .size_trial import PROFILES
        profile = next(p for p in PROFILES.values() if p.scale == scale)
        return FaceProfile(profile.mochi_fillet / scale)
    if base == "spherocube":
        return FaceProfile(5.8)
    if base in CROWN_PROFILES:
        return FaceProfile(*CROWN_PROFILES[base])
    return None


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


def _edge_scoops(body: cq.Shape, position: float, radius: float, depth: float) -> cq.Shape:
    """Measure one edge bisector, then replicate by reflection and cyclic symmetry."""
    origin = cq.Vector(position, 0, 0)
    direction = cq.Vector(0, 1, 1).normalized()
    ray = cq.Edge.makeLine(origin, origin + direction.multiply(SIZE))
    vertices = body.intersect(ray).Vertices()
    surface = max((vertex.Center() - origin).dot(direction) for vertex in vertices)
    transverse = (surface + radius - depth) / sqrt(2)
    sphere = wp_solid(cq.Workplane("XY").sphere(radius))
    cutters = []
    for axis, nominal in edge_feature_centers((-position, position)):
        center = tuple(value if i == axis else value / HALF * transverse
                       for i, value in enumerate(nominal))
        cutters.append(sphere.translate(center))
    return body.cut(*cutters)


def apply_edge_scallops(body: cq.Shape, end: float) -> cq.Shape:
    """Pair of scoops on each physical edge, clear of the central support."""
    radius, depth = 2.4, .75
    reach = sqrt(depth * (2*radius - depth))
    return _edge_scoops(body, position=min(5.2, end - reach), radius=radius, depth=depth)


def apply_edge_ribs(body: cq.Shape, *, outer=6.8) -> cq.Shape:
    """Rounded interrupted nicks leave finger-tracking ribs on the body edge."""
    cutters = []
    for axis, center in edge_feature_centers((-outer, -3.8, 3.8, outer)):
        dimensions = [4.6, 4.6, 4.6]
        dimensions[axis] = 1.1
        cutter = wp_solid(
            cq.Workplane("XY").box(*dimensions).edges().fillet(0.22).translate(center)
        )
        cutters.append(cutter)
    return body.cut(*cutters)


def apply_corner_pockets(body: cq.Shape) -> cq.Shape:
    """Scoop the three edge ends approaching each corner, leaving the apex intact.

    The opening spans less than 0.79 mm either side of its center, between
    the last rib and the start of the corner round at 9 mm.
    The remaining straight edge bridges each recess on a flat table.
    """
    return _edge_scoops(body, position=POCKET_POSITION, radius=POCKET_RADIUS, depth=.55)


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


def apply_nested_steps(body: cq.Shape, *, outer=NESTED_OUTER_PANEL) -> cq.Shape:
    for face in FACES:
        body = body.cut(face_panel_cutter(face, outer, NESTED_OUTER_DEPTH))
        body = body.cut(face_panel_cutter(face, NESTED_INNER_PANEL, NESTED_INNER_DEPTH))
    return body


def pip_cutter(
    surface: cq.Plane, depth: float, *, radius: float,
) -> cq.Shape:
    """A spherical recess measured inward along the local surface normal."""
    center = surface.origin + surface.zDir.multiply(radius - depth)
    # Keep both poles and the longitude seam outside the recessed cap.
    frame = cq.Plane(center, xDir=surface.zDir, normal=surface.xDir)
    return cq.Solid.makeSphere(radius, angleDegrees1=-90).moved(frame.location)


def pip_radius(depth: float, opening: float) -> float:
    """Sphere radius from the sagitta and chord diameter of a spherical cap."""
    return ((opening / 2) ** 2 + depth ** 2) / (2 * depth)


@lru_cache(maxsize=None)
def _fitted_outline(motif, limit):
    points = motif_outline(motif)
    if limit is None:
        return points
    # Periodic splines can extend past their control points (notably Book).
    if motif == "snowflake":
        bounds = cq.Workplane("XY").polyline(list(points)).close().wire().val().BoundingBox()
    else:
        bounds = cq.Workplane("XY").spline(list(points), periodic=True).val().BoundingBox()
    radius = max(abs(bounds.xmin), bounds.xmax, abs(bounds.ymin), bounds.ymax)
    factor = min(1.0, limit / radius)
    return tuple((x * factor, y * factor) for x, y in points)


@lru_cache(maxsize=256)
def _local_motif(motif, relief, limit, enlargement, impression, scale, mirror):
    from .impressions import profile_tool

    points = [(x*enlargement, y*enlargement*mirror) for x, y in _fitted_outline(motif, limit)]
    work = cq.Workplane("XY", origin=(0, 0, -relief))
    outline = work.polyline(points) if motif == "snowflake" else work.spline(points, periodic=True)
    flat = wp_solid(outline.close().extrude(relief+1))
    return profile_tool(flat, cq.Plane((0, 0, 0)), relief, scale, impression,
                        motif=motif, mirror=mirror)


def motif_cutter(
    face: str, surface: cq.Plane, motif: str, relief: float, *, limit=None,
    enlargement=1.0, impression="natural", scale=1.,
) -> cq.Shape:
    """Reuse the local sculpted cutter, placing it on the count tangent."""
    vertical = cq.Vector(*face_point(face, 0., 1., 0.))
    mirror = -1 if surface.yDir.dot(vertical) < 0 else 1
    return _local_motif(motif, relief, limit, enlargement, impression, scale, mirror).moved(surface.location)


def apply_corner_buttons(body, scale, radius, *, folds=True):
    """Cut a collar and three fading creases on each spherical corner patch."""
    from itertools import product
    from math import cos, sin

    land = HALF - radius
    # Follow the fillet at a fixed angle. Keep the original crest and
    # cut a little deeper in construction units on the smallest die.
    collar_angle = min(.42, 1.596 / radius)
    depth = .26 / scale
    rings, creases = [], []
    for signs in product((-1, 1), repeat=3):
        diagonal = cq.Vector(*signs).normalized()
        center = cq.Vector(*signs).multiply(land)
        ring_center = center + diagonal.multiply((radius + .56 - depth) * cos(collar_angle))
        rings.append(cq.Solid.makeTorus(
            (radius + .56 - depth) * sin(collar_angle), .56, ring_center, diagonal))
        if not folds:
            continue
        for axis in range(3):
            # A tangent cylinder runs out through the skin as the edge
            # rounds away. Bury the start in the collar to avoid a flat end.
            toward = cq.Vector(*(s * (-2 if i == axis else 1)
                                 for i, s in enumerate(signs))).normalized()
            angle = collar_angle + .462 / radius
            normal = diagonal.multiply(cos(angle)) + toward.multiply(sin(angle))
            tangent = toward.multiply(cos(angle)) - diagonal.multiply(sin(angle))
            start = center + normal.multiply(radius + .49 - depth) - tangent.multiply(.50)
            creases.append(cq.Solid.makeCylinder(.49, 3, start, tangent))
    buttoned = body.cut(*rings)
    return buttoned.cut(*creases) if creases else buttoned
