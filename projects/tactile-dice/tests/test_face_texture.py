"""Check physical clearances against real marking tools without a catalog of builds."""
import pytest
import cadquery as cq

from tactile_dice import project
from tactile_dice.blueprints.d6.body import BodySpec, resolve_body_spec
from tactile_dice.blueprints.d6.geometry import face_plane, pip_cutter, pip_radius
from tactile_dice.blueprints.d6.parameters import PIPS
from tactile_dice.blueprints.d6.texture import full_face_tools
from tactile_dice.blueprints.d6.variations import available_traits, variation_specs


def test_saved_border_and_new_default_are_distinct():
    old = "custom--balanced--plain--plain--plain--woven"
    new = project.resolve_design("d6", {"texture": "woven"})
    assert new["body"] != old
    assert resolve_body_spec(new["body"]).coverage == "full"
    assert resolve_body_spec(old).coverage == "border"
    assert project.resolve_design("d6", {"texture": "woven", "coverage": "border"})["body"] == old
    for extra in ({"strength": "subtle"}, {"coverage": "full"}):
        with pytest.raises(ValueError, match="texture"):
            project.resolve_design("d6", extra)


def test_finish_variations_preserve_other_choices():
    spec = project.DesignSpec(**project.resolve_design("d6", {"texture": "linen", "strength": "subtle"}))
    assert len(variation_specs(spec, "strength")) == 3
    variants = variation_specs(spec, "coverage")
    assert {resolve_body_spec(v.body).coverage for v in variants} == {"full", "border"}
    assert all(resolve_body_spec(v.body).strength == "subtle" for v in variants)
    plain = project.DesignSpec(**project.resolve_design("d6", {}))
    assert not {"coverage", "strength"}.intersection(available_traits(plain))


@pytest.mark.parametrize("texture", list(project.TEXTURE_OPTIONS)[1:])
@pytest.mark.parametrize("value", [5, 6])
def test_dense_nested_face_has_detail_and_clearance(texture, value):
    spec = BodySpec(face="nested", texture=texture)
    z = 11.55
    depth = .65 / (2/3)
    tools = [pip_cutter(face_plane("+Z", 4.3*x, 4.3*y, z), depth,
                        radius=pip_radius(depth, 3.68)) for x, y in PIPS[value]]
    detail = full_face_tools(spec, 2/3, "+Z", tools)
    assert detail is not None
    blank = cq.Workplane().box(24, 24, 2*z).val()
    solid = blank.cut(detail)
    assert solid.isValid() and len(solid.Solids()) == 1
    assert solid.Volume() < blank.Volume()
    # Compare the actual removed material, excluding the cutter above the face.
    relief = blank.intersect(detail)
    assert all(relief.distance(tool) * 2/3 >= .39 for tool in tools)


@pytest.mark.parametrize("texture", list(project.TEXTURE_OPTIONS)[7:])
def test_new_border_preserves_center(texture):
    spec = BodySpec(texture=texture, coverage="border", strength="pronounced")
    die = project.build_body(spec.slug, "16")
    assert die.isInside((0, 0, 7.99))
    assert die.Volume() < project.build_body(BodySpec().slug, "16").Volume()


@pytest.mark.parametrize("intensity", [.65, .9, 1.15])
def test_round_pip_clearance_matches_solid_distance(intensity):
    from tactile_dice.blueprints.d6.texture import _clearance, MARGIN

    scale = 2/3
    depth = intensity * .65 / .9 / scale
    plane = face_plane("-Y", 0, 0, 11.55)
    tool = pip_cutter(face_plane("-Y", 4.3, 0, 11.55), depth, radius=pip_radius(depth, 3.68))
    clear = _clearance(plane, scale, [tool])
    for i in range(32):
        x, y = i/10, .35
        point = plane.toWorldCoords((x/scale, y/scale, 0))
        distance = tool.distance(cq.Vertex.makeVertex(*point.toTuple())) * scale
        assert clear(x, y, .54) == (distance >= MARGIN + .54)


def test_impossible_pattern_reports_the_face():
    obstacle = cq.Workplane().box(26, 26, 26).val()
    with pytest.raises(ValueError, match="5 face"):
        full_face_tools(BodySpec(texture="woven"), 2/3, "-Y", [obstacle])


@pytest.mark.parametrize("texture", ["woven", "hammered", "honeycomb"])
@pytest.mark.parametrize("intensity", [.65, 1.15])
def test_compact_five_keeps_texture_at_both_depth_extremes(texture, intensity):
    depth = intensity * .65 / .9 / (2/3)
    tools = [pip_cutter(face_plane("-Y", 4.3*x, 4.3*y, 11.55), depth,
                        radius=pip_radius(depth, 3.68)) for x, y in PIPS[5]]
    spec = BodySpec(face="nested", texture=texture)
    assert full_face_tools(spec, 2/3, "-Y", tools).Solids()


@pytest.mark.parametrize("texture", ["satin", "fluted", "hammered", "linen"])
def test_border_strength_separation_at_compact_size(monkeypatch, texture):
    from tactile_dice.blueprints.d6 import surfaces

    scale = 2/3
    monkeypatch.setattr(surfaces, "cut_faces", lambda body, cutter: cutter)
    depths = [-surfaces.apply_texture(None, texture, 0, scale, level).BoundingBox().zmin * scale
              for level in ("subtle", "distinct", "pronounced")]
    assert all(b - a >= .06 - 1e-6 for a, b in zip(depths, depths[1:]))


@pytest.mark.parametrize("texture", ["woven", "hammered", "knit", "topographic"])
def test_crowded_mahjong_character_keeps_texture(texture):
    from tactile_dice.blueprints.d6.body import count_surface_plane
    from tactile_dice.blueprints.d6.face_marks import cutters

    body = BodySpec(face="nested", texture=texture)
    tools = cutters("mahjong-characters", 4, "-X",
                    lambda face, x, y: count_surface_plane(body, face, x, y),
                    4.30, .975, 2/3)
    relief = full_face_tools(body, 2/3, "-X", tools)
    assert relief.isValid() and relief.Solids()
    assert relief.distance(tools[0]) * 2/3 >= .399


def test_pattern_catalogue_is_complete_and_bounds_every_repeat():
    import tomllib
    from tactile_dice import printing
    from tactile_dice.blueprints.d6 import patterns

    with (printing.ROOT / "treatments.toml").open("rb") as source:
        intended = tomllib.load(source)["textures"]
    assert [label for label, _ in patterns.OPTIONS.values()] == list(intended)
    assert set(patterns.OPTIONS) == set(patterns.CELLS) | set(patterns.LINES) | {"topographic"}
    for name, (_, radius) in patterns.CELLS.items():
        r = radius * .86
        for phase in range(4 if name in {"brushed", "burlap", "cells"} else 1):
            tools = list(patterns.repeats(name, [(0, 0, phase, 0, r)], .30))
            assert tools
            for tool in tools:
                assert tool.isValid(), name
                points, _ = tool.tessellate(.01, .1)
                assert max(p.x*p.x + p.y*p.y for p in points) <= r*r + 1e-6, name
            for a, b in zip(tools, tools[1:]):
                assert a.distance(b) >= .399, name


def test_compact_border_remains_inside_the_nested_terrace():
    from tactile_dice.blueprints.d6 import patterns

    scale = 16/24
    for name in patterns.OPTIONS:
        row = list(patterns.border(name, scale, .30))
        for tool in row:
            box = tool.BoundingBox()
            assert max(abs(box.ymin), abs(box.ymax)) * scale < .46, name
            assert max(abs(box.xmin), abs(box.xmax)) <= 6.55, name
            assert -box.zmin * scale == pytest.approx(.30, abs=1e-6)
        assert all(a.distance(b) * scale >= .399 for a, b in zip(row, row[1:])), name


def test_topographic_wraps_a_single_mark():
    depth = .975
    tool = pip_cutter(face_plane("+Z", 0, 0, 12), depth,
                      radius=pip_radius(depth, 3.68))
    detail = full_face_tools(BodySpec(texture="topographic"), 2/3, "+Z", [tool])
    assert not detail.isInside((0, 0, 11.9))
    for radius in (2.30, 3.45):
        for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
            assert detail.isInside((dx*radius*1.5, dy*radius*1.5, 11.9))


@pytest.mark.parametrize("mm,value", [(16, 5), (20, 5), (20, 6)])
def test_crowded_topographic_contours_follow_the_marks(mm, value):
    from tactile_dice.blueprints.d6.size_trial import PROFILES

    profile = PROFILES[str(mm)]
    scale = profile.scale
    depth = profile.standard_depth / scale
    centers = [(4.3*x, 4.3*y) for x, y in PIPS[value]]
    tools = [pip_cutter(face_plane("+Z", x, y, 11.55), depth,
                        radius=pip_radius(depth, 3.68)) for x, y in centers]
    detail = full_face_tools(BodySpec(face="nested", texture="topographic"),
                             scale, "+Z", tools)
    # Each arc must follow a pip or the group, even on a crowded face.
    arcs = [edge.arcCenter() for edge in detail.Edges() if edge.geomType() == "CIRCLE"]
    assert arcs
    for point in arcs:
        assert any(abs(point.x-x) < 1e-6 and abs(point.y-y) < 1e-6
                   for x, y in [*centers, (0, 0)])


@pytest.mark.parametrize("base", ["pebble", "pillow"])
def test_light_texture_core_follows_all_six_compact_crowns(base):
    from tactile_dice.blueprints.d6.geometry import FACES, surface_profile
    from tactile_dice.blueprints.d6.texture import DEPTH

    scale = project.PROFILES["16"].scale
    profile = surface_profile(base, scale)
    depth = DEPTH["subtle"] / scale
    core = profile.solid(depth)
    assert core.isValid() and len(core.Solids()) == 1
    for face in FACES:
        # Check the apex, crown and rounded shoulder along their own normals.
        for offset in (0, 4, 10):
            plane = profile.plane(face, offset, 0)
            assert core.isInside((plane.origin - plane.zDir.multiply(depth + .001)).toTuple())
            assert not core.isInside((plane.origin - plane.zDir.multiply(depth - .001)).toTuple())


def test_pebble_light_grain_border_preserves_detail_and_counts():
    from collections import Counter
    from tactile_dice.blueprints.d6.parameters import FACE_VALUES

    body = BodySpec(base="pebble", texture="grain", coverage="border", strength="subtle")
    die, groups = project.build_preview_spec(project.DesignSpec(body.slug, "pips", "bold", "16"))
    assert die.isValid() and len(die.Solids()) == 1

    def face_counts(group):
        counts = Counter()
        for face in group.Faces():
            point = face.Center().toTuple()
            axis = max(range(3), key=lambda i: abs(point[i]))
            counts[("+" if point[axis] > 0 else "-") + "XYZ"[axis]] += 1
        return counts

    parts = {name: group for name, group, _ in groups}
    assert face_counts(parts["Markings"]) == FACE_VALUES
    assert set(face_counts(parts["Texture"])) == set(FACE_VALUES)


@pytest.mark.parametrize("name", ["books", "lightning", "paper-planes"])
def test_fluted_border_clears_the_actual_motif_outline(name, monkeypatch):
    from tactile_dice.blueprints.d6 import die, fields, surfaces

    mark = die.motif_cutter("+Z", face_plane("+Z", 4.7, 4.7, 12),
                            die.MOTIF_STYLES[name], .9)
    extent = fields.marking_extent({"+Z": [mark]}, 0.)
    monkeypatch.setattr(surfaces, "cut_faces", lambda body, cutter: cutter)
    cuts = surfaces.apply_texture(None, "fluted", 0, extent=extent)
    # Compare actual projected spline extrema with the four strips.
    box = mark.BoundingBox()
    for tool in cuts.Solids():
        b = tool.BoundingBox()
        assert max(b.xmin - box.xmax, box.xmin - b.xmax,
                   b.ymin - box.ymax, box.ymin - b.ymax) >= .3999


def test_compact_weave_keeps_both_threads_and_contours_keep_their_center():
    from tactile_dice.blueprints.d6.texture import _compact_tools

    plane = face_plane("+Z", 0, 0, 12)
    def compact(kind):
        return _compact_tools(kind, 4., .22, 1., plane, [], None, None, "+Z")

    for kind in ("woven", "linen"):
        slots = compact(kind).Solids()
        assert len(slots) >= 8 and len(slots) % 2 == 0
        for left, right in zip(slots[::2], slots[1::2], strict=True):
            assert .399 <= left.distance(right) <= .55
    arcs = [e for e in compact("topographic").Edges() if e.geomType() == "CIRCLE"]
    assert arcs
    for arc in arcs:
        center = arc.arcCenter()
        assert abs(center.x) + abs(center.y) < 1e-6
