"""Font-independent face markings, in the shared 24 mm construction frame."""

from math import hypot
import cadquery as cq

FACE_MARK_OPTIONS = {
    "mahjong-characters": ("Mahjong characters", "Chinese numerals 一 through 六."),
    "mahjong-bamboo": ("Mahjong bamboo", "Bamboo stalks with a bird on the one face."),
    "mahjong-circles": ("Mahjong circles", "Ringed count marks."),
    "ace": ("Ace", "Classic pips with an A on the one face."),
}

# Simplified monoline glyphs. All paths fit within the central count field.
GLYPHS = {
    1: (((-3, 0), (3, 0)),),
    2: (((-2.5, 2), (2.5, 2)), ((-3.3, -2), (3.3, -2))),
    3: (((-2.7, 3), (2.7, 3)), ((-2.2, 0), (2.2, 0)), ((-3.4, -3), (3.4, -3))),
    4: (((-4, -3), (-4, 3), (4, 3), (4, -3), (-4, -3)),
        ((-1.25, 3), (-1.25, 0), (-2, -1)), ((1.25, 3), (1.25, -0.7), (4, -0.7))),
    5: (((-3, 3), (3, 3)), ((-0.6, 3), (-1.7, -3)),
        ((-2.6, 0.6), (2.1, 0.6), (2.1, -3)), ((-3.5, -3), (3.5, -3))),
    6: (((0, 4.35), (0.7, 3.25)), ((-3.5, 1.5), (3.5, 1.5)),
        ((-1.4, -0.5), (-3.3, -3)), ((1.4, -0.5), (3.3, -3))),
    "A": (((-3, -3), (0, 3.5), (3, -3)), ((-1.6, 0), (1.6, 0))),
}


def stroke_tools(plane, paths, width, depth):
    """Rounded strokes; adjacent pieces overlap to create continuous recesses."""
    for path in paths:
        for x, y in path:
            yield cq.Workplane(plane).center(x, y).circle(width / 2).extrude(depth).val()
        for (x, y), (u, v) in zip(path, path[1:]):
            length = hypot(u-x, v-y)
            dx, dy = -(v-y)*width/(2*length), (u-x)*width/(2*length)
            yield cq.Workplane(plane).polyline([
                (x+dx, y+dy), (u+dx, v+dy), (u-dx, v-dy), (x-dx, y-dy),
            ]).close().extrude(depth).val()


def merged_strokes(plane, paths, width, depth):
    pieces = tuple(stroke_tools(plane, paths, width, depth))
    return pieces[0].fuse(*pieces[1:]).clean()


def cutters(style, value, face, surface_at, pitch, depth, scale, *, framed_texture=False):
    """Yield special marking tools; None means use the ordinary pip layout."""
    from .geometry import face_point, motif_cutter
    from .parameters import PIPS

    def floor(u, v):
        surface = surface_at(face, u, v)
        return cq.Plane(surface.origin - surface.zDir.multiply(depth),
                        xDir=surface.xDir, normal=surface.zDir)

    span = depth + 1
    if style == "mahjong-characters" or (style == "ace" and value == 1):
        plane = floor(0, 0)
        # Enlarge the whole glyph within the 13.5 mm count field; keep
        # stroke thickness independent so the interior lands stay open.
        factor = 1.04 if framed_texture and scale < 1 else 1.2
        paths = tuple(tuple((x * factor, y * factor) for x, y in path)
                      for path in GLYPHS[value if style == "mahjong-characters" else "A"])
        if plane.yDir.dot(cq.Vector(*face_point(face, 0, 1, 0))) < 0:
            paths = tuple(tuple((x, -y) for x, y in path) for path in paths)
        return (merged_strokes(plane, paths, max(0.9, 0.65 / scale), span),)
    if style == "mahjong-bamboo":
        if value == 1:
            return (motif_cutter(face, surface_at(face, 0, 0), "duckling", depth,
                                 enlargement=1.6),)
        def bamboo():
            # Keep the tip at least 0.4 mm from the nested count field
            # at full size; compact decorated dice already use 4.3.
            stalk_pitch = min(pitch, 4.5)
            for x, y in PIPS[value]:
                plane = floor(x * stalk_pitch, y * stalk_pitch)
                # Compact stalks omit the fine joint at 16 mm.
                paths = (((0, -1.25), (0, 1.25)),)
                if scale > 2/3:
                    paths += (((-0.65, 0), (0.65, 0)),)
                yield merged_strokes(plane, paths, 1.15, span)
        return bamboo()
    if style == "mahjong-circles":
        def circles():
            for x, y in PIPS[value]:
                plane = floor(x*pitch, y*pitch)
                yield cq.Workplane(plane).circle(1.65).circle(0.55).extrude(span).val()
        return circles()
    return None
