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
    ("pillow", "fluting", "cushions", "20"),
    ("balanced", "chain", "knots", "24"),
    ("pillow", "piping", "buttons", "16"),
])
def test_ornament_pair(base, edge, corner, size):
    slug = project.make_custom_body_slug(base, edge=edge, corner=corner)
    shape = project.build_body(slug, size)
    plain = project.build_body(project.make_custom_body_slug(base), size)
    assert shape.isValid() and len(shape.Solids()) == 1
    assert shape.Volume() < plain.Volume() - .15
    box = shape.BoundingBox()
    assert (box.xlen, box.ylen, box.zlen) == pytest.approx([int(size)]*3, abs=.01)
    if edge in {"rope", "piping", "pearls"}:
        supported = build_showcase_print(shape, size=int(size))
        assert supported.isValid() and len(supported.Solids()) == 1


def test_complete_edge_corner_cross_product_on_round_shoulders():
    for base, edge, corner in product(("balanced", "mochi", "pillow"), EDGES, CORNERS):
        traits = dict(base=base, edge=edge, corner=corner, texture="linen", strength="subtle")
        spec = project.resolve_design("d6", traits)
        assert project.resolve_design("d6", spec) == spec
