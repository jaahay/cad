"""Create selection samples directly from the designer geometry."""
from math import ceil
from tactile_dice import project as p
from tactile_dice.blueprints.d6.body import BodySpec
from tactile_dice.blueprints.d6.texture import full_face_tools
from .preview import Illustration


def top_cut(body, tool):
    """Keep tools at the one-face center, clear of all side markings."""
    from tactile_dice.blueprints.d6.parameters import HALF
    return body.cut(tool) if tool.BoundingBox().zmin > HALF * .75 else body


def drawing(trait, key):
    if trait == "numbers":
        # Only the top face is visible. Skip boolean cuts on the other five.
        spec = BodySpec("balanced")
        profile = p.PROFILES["16"]
        body = p.build_body_spec(spec, profile)
        solid = p.finish_die(body, spec, key, profile=profile, cut=top_cut)
        top = max(solid.Faces(), key=lambda f: f.Center().z)
        return [polyline(edge) for wire in top.innerWires() for edge in wire.Edges()]
    tracker = Illustration()
    if trait == "impression":
        # A close-up swatch uses the exact dot cutter on a patch of the
        # Classic face at construction scale, not an idealized drawing.
        from .blueprints.d6.die import mark_layout, pip_mark
        from .blueprints.d6.geometry import box_shape, face_plane, pip_radius
        from .blueprints.d6.parameters import HALF
        profile = p.PROFILES["16"]
        _, opening, _ = mark_layout(BodySpec("balanced"), "pips", profile)
        depth = profile.standard_depth / profile.scale
        patch = box_shape(5.5, 5.5, 2., (0, 0, HALF-1))
        tracker.record("Body", patch)
        cutter = pip_mark(face_plane("+Z", 0, 0, HALF), depth,
                          pip_radius(depth, opening), profile.scale, key)
        tracker.record("Markings", patch.cut(cutter))
        return tracker.groups(profile.scale, sculpted=True)
    profile = p.PROFILES["16"]
    if trait == "texture":
        # An unmarked, face-on sample exposes the whole repeat. Build only
        # the visible side. Finish the relief just like the actual die.
        body = p.build_body_spec(BodySpec(), profile, record=tracker.record)
        if key != "plain":
            tools = full_face_tools(BodySpec(texture=key), profile.scale, "+Z", [])
            tracker.record("Texture", body.cut(tools))
    else:
        choices = {trait: key}
        if key == "buttons":
            choices["base"] = "pillow"
        p.build_body_spec(BodySpec(**choices), profile, record=tracker.record)
    return tracker.groups(profile.scale)


def polyline(edge):
    # Sample by length so closed outlines with coincident ends survive.
    n = 1 if edge.geomType() == "LINE" else max(12, ceil(edge.Length() / .07))
    return [(point.x, point.y) for point in edge.positions([i/n for i in range(n+1)])]


def groups():
    return [
        ("Shape", "base", p.BASE_OPTIONS, "Pick a shape. Try Pillow for a plump cushion or Beveled for cut stone."),
        ("Edges", "edge", p.EDGE_OPTIONS, "Shown on Classic. Pebble keeps its smooth edges."),
        ("Corners", "corner", p.CORNER_OPTIONS, "Buttons use Pillow. Other samples use Classic. Try smooth edges or piping to leave room at the tips."),
        ("Faces", "face", p.FACE_OPTIONS, "Choose Classic or Beveled for an inset panel. For texture, use smooth faces or Nested Steps."),
        ("Texture", "texture", p.TEXTURE_OPTIONS, "Whole face on Classic, shown without numbers. The pattern leaves a gap around your numbers."),
        ("Numbers", "numbers", p.MARK_OPTIONS, "Enlarged symbols from the one face. Sizes vary to show detail. Which little symbol would you like to count?"),
        ("Impression shape", "impression", {k: v for k, v in p.IMPRESSION_OPTIONS.items() if k != "natural"}, "Compare the interiors of count marks."),
    ]
