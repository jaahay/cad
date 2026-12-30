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

    def record_edges(body, *args):
        edged = cut(body, *args)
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


@pytest.mark.parametrize("edge", EDGES)
def test_compact_patterns_leave_rail_and_separate_grooves(edge):
    from itertools import combinations
    from tactile_dice.blueprints.d6.ornaments import half_edge

    scale = 16 / 24
    for corner in ("plain", "rosettes"):
        tools = half_edge(edge, scale, corner).Solids()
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
