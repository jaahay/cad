"""Draw hidden-line projections from the same solids used by the designer."""
from math import ceil
from OCP.BRepLib import BRepLib
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
from cadquery import Shape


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
        return [polyline(edge) for wire in top.innerWires() for edge in wire.Edges()], []
    else:
        choices = {trait: key}
        if key == "buttons":
            choices["base"] = "pillow"
        if trait == "texture" and key != "plain":
            choices["coverage"] = "border"
        solid = p.build_body(BodySpec(**choices).slug, "16")
        direction = (1, -1.5, 1.3)
    return project_lines(solid, direction)


def project_lines(solid, direction=(1, 1.45, 1.25)):
    # Align verticals with the page. Keep tangent guides separate for lighter ink.
    view = gp_Ax2(gp_Pnt(), gp_Dir(*direction), gp_Dir(-direction[1], direction[0], 0))
    hlr = HLRBRep_Algo()
    hlr.Add(solid.wrapped)
    hlr.Projector(HLRAlgo_Projector(view))
    hlr.Update()
    hlr.Hide()
    visible = HLRBRep_HLRToShape(hlr)
    lines, guides = [], []
    for group, target in ((visible.VCompound(), lines), (visible.OutLineVCompound(), lines),
                          (visible.Rg1LineVCompound(), guides)):
        if not group.IsNull():
            BRepLib.BuildCurves3d_s(group, 1e-6)
            target.extend(polyline(edge) for edge in Shape(group).Edges() if edge.Length() > 1e-5)
    return lines, guides


def polyline(edge):
    # Sample by length so closed outlines with coincident ends survive.
    n = 1 if edge.geomType() == "LINE" else max(12, ceil(edge.Length() / .07))
    return [(point.x, point.y) for point in edge.positions([i/n for i in range(n+1)])]


def groups():
    return [
        ("Shape", "base", p.BASE_OPTIONS, "Start with a silhouette. Try Pillow for a plump cushion or Faceted for cut stone."),
        ("Edges", "edge", p.EDGE_OPTIONS, "Shown on Balanced. Pebble keeps its natural edges."),
        ("Corners", "corner", p.CORNER_OPTIONS, "Buttons need Pillow with natural edges. Pockets fit Balanced and Faceted."),
        ("Faces", "face", p.FACE_OPTIONS, "Choose Balanced or Faceted for an inset panel. For texture, use natural faces or Nested Steps."),
        ("Textures", "texture", p.TEXTURE_OPTIONS, "Border samples on Balanced. Try Full face to carry the pattern around the marks."),
        ("Numbers", "numbers", p.MARK_OPTIONS, "Enlarged symbols from the one face. Sizes vary to show detail. Which little symbol would you like to count?"),
    ]
