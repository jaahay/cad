"""Exercise each treatment on a real solid and combinations without a CAD sweep."""
from itertools import product

import pytest

from tactile_dice import project
from tactile_dice.blueprints.d6.ornaments import CORNERS, EDGES
from tactile_dice.manufacturing import build_showcase_print


@pytest.mark.parametrize("base,edge,corner,size", [
    ("faceted", "rope", "gemstones", "16"),
    ("mochi", "pearls", "rosettes", "16"),
    ("balanced", "reeding", "dimples", "20"),
    ("pillow", "saddle", "pinches", "16"),
    ("mochi", "braid", "shells", "24"),
    ("balanced", "scales", "stepped-caps", "16"),
    ("pillow", "stitching", "blossoms", "20"),
    ("balanced", "bamboo", "pockets", "16"),
    ("pillow", "fluting", "cushions", "16"),
    ("balanced", "chain", "knots", "24"),
    ("pillow", "piping", "buttons", "16"),
])
def test_ornament_pair(base, edge, corner, size, monkeypatch):
    from tactile_dice.blueprints.d6 import ornaments

    # Observe the existing cut in the construction frame. If either stage
    # misses the body, material removed by the other must not hide it.
    cut = ornaments.cut_edges
    stages = []

    def record_edges(body, *args, **kwargs):
        edged = cut(body, *args, **kwargs)
        stages.extend((body.Volume(), edged.Volume()))
        return edged

    monkeypatch.setattr(ornaments, "cut_edges", record_edges)
    slug = project.make_custom_body_slug(base, edge=edge, corner=corner)
    shape = project.build_body(slug, size)
    assert shape.isValid() and len(shape.Solids()) == 1
    plain, edged = stages
    assert plain - edged > .15, edge
    assert edged - shape.Volume() / (int(size) / 24)**3 > .15, corner
    box = shape.BoundingBox()
    assert (box.xlen, box.ylen, box.zlen) == pytest.approx([int(size)]*3, abs=.01)
    if edge in {"rope", "piping", "pearls", "fluting"}:
        supported = build_showcase_print(shape, size=int(size))
        assert supported.isValid() and len(supported.Solids()) == 1


def test_edge_corner_recipes_round_trip_without_building_geometry():
    for base, edge, corner in product(("balanced", "mochi", "pillow"), EDGES, CORNERS):
        traits = dict(base=base, edge=edge, corner=corner, texture="linen", strength="subtle")
        spec = project.resolve_design("d6", traits)
        assert project.resolve_design("d6", spec) == spec


@pytest.mark.parametrize("edge", [*EDGES, "soft-ridges", "ribs"])
def test_compact_patterns_leave_rail_and_separate_grooves(edge):
    from itertools import combinations
    from tactile_dice.blueprints.d6.ornaments import half_edge
    from tactile_dice.blueprints.d6.fields import edge_space

    scale = 16 / 24
    for corner in ("plain", "rosettes", "pockets"):
        tools = half_edge(edge, scale, edge_space(corner, scale, 3)).Solids()
        for tool in tools:
            # Saddle uses a large sphere. Its cap is the part below the tangent.
            box = tool.BoundingBox()
            if edge == "saddle":
                reach = (box.xlen**2 / 4 - tool.Center().z**2)**.5
                assert tool.Center().x - reach > 3
            else:
                assert box.xmin > 3
        for first, second in combinations(tools, 2):
            assert first.distance(second) * scale >= .4 - 1e-6


@pytest.mark.parametrize("base, edge, corner, face, texture, coverage, style, size", [
    ("pebble", "rope", "buttons", "contour", "knit", "border", "pips", "16"),
    ("barrel", "fluting", "blossoms", "beveled", "tiles", "full", "pips", "24"),
    ("spherocube", "ribs", "gemstones", "nested", "hammered", "border", "mahjong-circles", "20"),
])
def test_shared_space_on_finished_die(base, edge, corner, face, texture, coverage, style, size):
    body = project.make_custom_body_slug(base, edge, corner, face, texture, coverage)
    design = project.DesignSpec(body, style, "standard", size)
    die, groups = project.build_preview_spec(design)
    assert die.isValid() and len(die.Solids()) == len(die.Shells()) == 1
    parts = {name: group for name, group, _ in groups}
    assert set(parts) == {"Body", "Corners", "Edges", "Faces", "Texture", "Markings"}
    # An entire face can lose its treatment while the group still exists.
    for group in ("Texture", "Markings", "Faces"):
        sides = set()
        for patch in parts[group].Faces():
            point = patch.Center().toTuple()
            axis = max(range(3), key=lambda i: abs(point[i]))
            sides.add((axis, point[axis] > 0))
        assert len(sides) == 6, group
    if style == "pips":
        assert len(parts["Markings"].Faces()) == 21
    if corner == "blossoms":
        assert len(parts["Corners"].Faces()) == 8 * 6
    if base == "pebble":
        supported = build_showcase_print(die, size=int(size))
        assert supported.isValid() and len(supported.Solids()) == 1


def test_framed_marks_do_not_reach_the_contour():
    from tactile_dice.blueprints.d6.die import mark_layout
    from tactile_dice.blueprints.d6.body import BodySpec

    for base in project.BASE_OPTIONS:
        for frame in ("nested", "contour", "beveled", "cushioned", "frame"):
            for profile in project.PROFILES.values():
                pitch, opening, limit = mark_layout(BodySpec(base, face=frame), "books", profile)
                radius = max(opening/2, limit)
                assert (6.75 - pitch - radius) * profile.scale >= .399
                assert (pitch - 2*radius) * profile.scale >= .399


def test_pockets_leave_a_printable_bridge_to_the_last_rib():
    from math import sqrt

    slug = project.make_custom_body_slug("balanced", "ribs", "pockets")
    die = project.build_body(slug, "24")
    y = 9 + 3/sqrt(2) - .001
    # Probe the surface across both recesses and the intervening land.
    for x, inside in ((6.92, False), (6.96, True), (7.36, True), (7.41, False)):
        assert die.isInside((x, y, y)) == inside


def test_small_scallops_reserve_the_corner_bridge():
    from math import sqrt

    slug = project.make_custom_body_slug("balanced", "scallops", "pockets")
    die = project.build_body(slug, "16")
    y = (9 + 3/sqrt(2) - .001) * 2/3
    for x, inside in ((6.72, False), (6.76, True), (7.36, True), (7.41, False)):
        assert die.isInside((x*2/3, y, y)) == inside


def test_finished_solid_rejects_enclosed_cavities():
    import cadquery as cq
    from tactile_dice.blueprints.d6.body import BodySpec, checked_solid

    hollow = cq.Workplane().box(16, 16, 16).val().cut(cq.Solid.makeSphere(2, angleDegrees1=-90))
    assert hollow.isValid() and len(hollow.Solids()) == 1
    with pytest.raises(ValueError, match="internal cavities"):
        checked_solid(hollow, BodySpec())
