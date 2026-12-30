"""Create selection samples directly from the designer geometry."""
from math import ceil
from tactile_dice import project as p
from tactile_dice.blueprints.d6.body import BodySpec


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
    else:
        choices = {trait: key}
        if key == "buttons":
            choices["base"] = "pillow"
        if trait == "texture" and key != "plain":
            choices["coverage"] = "border"
        solid = p.build_body(BodySpec(**choices).slug, "16")
        return (("Body", solid, "#E8E1D3"),)


def polyline(edge):
    # Sample by length so closed outlines with coincident ends survive.
    n = 1 if edge.geomType() == "LINE" else max(12, ceil(edge.Length() / .07))
    return [(point.x, point.y) for point in edge.positions([i/n for i in range(n+1)])]


def groups():
    return [
        ("Shape", "base", p.BASE_OPTIONS, "Start with a silhouette. Try Pillow for a plump cushion or Faceted for cut stone."),
        ("Edges", "edge", p.EDGE_OPTIONS, "Shown on Balanced. Pebble keeps its natural edges."),
        ("Corners", "corner", p.CORNER_OPTIONS, "Buttons use Pillow. Other samples use Balanced. Try natural edges or piping to leave room at the tips."),
        ("Faces", "face", p.FACE_OPTIONS, "Choose Balanced or Faceted for an inset panel. For texture, use natural faces or Nested Steps."),
        ("Textures", "texture", p.TEXTURE_OPTIONS, "Border samples on Balanced. Try Full face to carry the pattern around the marks."),
        ("Numbers", "numbers", p.MARK_OPTIONS, "Enlarged symbols from the one face. Sizes vary to show detail. Which little symbol would you like to count?"),
    ]
