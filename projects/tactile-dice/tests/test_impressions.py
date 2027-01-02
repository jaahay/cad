"""Focused checks of the count footprint, floor depth and profile identity."""
from dataclasses import replace
from itertools import product

import cadquery as cq
import pytest

from tactile_dice import project
from tactile_dice.blueprints.d6.body import BodySpec
from tactile_dice.blueprints.d6.die import MARK_STYLES, mark_layout, pip_mark
from tactile_dice.blueprints.d6.design import DesignSpec, INTENSITY_DEPTHS
from tactile_dice.blueprints.d6.face_marks import cutters
from tactile_dice.blueprints.d6.fields import count_surface_plane
from tactile_dice.blueprints.d6.geometry import face_plane, motif_cutter, pip_radius
from tactile_dice.blueprints.d6.impressions import impression_choices
from tactile_dice.blueprints.d6.parameters import FACE_VALUES, PIPS
from tactile_dice.blueprints.d6.variations import variation_specs


def test_configuration_roundtrips_and_deduplicates_original_defaults():
    for style, size, intensity in product(MARK_STYLES, project.PROFILES, INTENSITY_DEPTHS):
        original = DesignSpec(BodySpec().slug, style, intensity, size)
        variants = variation_specs(original, "impression")
        assert {v.impression for v in variants} == set(impression_choices(style))
        assert len({v.slug for v in variants}) == len(variants)
        for spec in variants:
            assert project.resolve_design("d6", spec.as_dict()) == spec.as_dict()
            assert replace(spec, impression=original.impression) == original
    assert DesignSpec("facet", "pips").impression == "rounded"
    assert DesignSpec("facet", "paws").impression == "flat"
    assert DesignSpec("facet", "ace").impression == "natural"


@pytest.mark.parametrize("impression", impression_choices("pips"))
def test_compact_dots_preserve_every_count(impression):
    spec = BodySpec("balanced")
    profile = project.PROFILES["16"]
    die = project.build_design(spec.slug, "pips", size="16", impression=impression)["die"]
    assert die.isValid() and len(die.Solids()) == len(die.Shells()) == 1
    bounds = die.BoundingBox()
    assert (bounds.xlen, bounds.ylen, bounds.zlen) == pytest.approx((16, 16, 16), abs=.01)
    pitch, _, _ = mark_layout(spec, "pips", profile)
    for face, value in FACE_VALUES.items():
        for x, y in PIPS[value]:
            frame = count_surface_plane(spec, face, x*pitch, y*pitch)
            point = (frame.origin - frame.zDir.multiply(.08)).multiply(profile.scale)
            assert not die.isInside(point.toTuple(), 1e-6), (face, x, y)


def test_dot_profiles_have_distinct_interiors():
    scale, depth, opening = 2/3, .975, 3.75
    plane = face_plane("+Z", 0, 0, 12)
    stock = cq.Workplane("XY").box(6, 6, 2).translate((0, 0, 11)).val()
    volumes = []
    for impression in impression_choices("pips"):
        mark = pip_mark(plane, depth, pip_radius(depth, opening), scale, impression)
        cut = stock.cut(mark)
        assert cut.isValid()
        volumes.append(cut.Volume())
        # No profile cuts below the configured floor.
        assert cut.isInside((0, 0, 12-depth-.02), 1e-6)
    assert min(abs(a-b) for i, a in enumerate(volumes) for b in volumes[i+1:]) > .01


@pytest.mark.parametrize("motif", ["leaf", "paw", "heart", "shell", "flower", "snowflake", "claw"])
def test_detailed_motifs_stay_in_the_same_footprint(motif):
    plane = face_plane("+Z", 0, 0, 12)
    args = dict(limit=1.85, scale=2/3)
    flat = motif_cutter("+Z", plane, motif, .98, impression="flat", **args)
    detail = motif_cutter("+Z", plane, motif, .98, impression="detailed", **args)
    assert detail.isValid() and len(detail.Solids()) == 1
    assert detail.Volume() < flat.Volume()
    b, a = detail.BoundingBox(), flat.BoundingBox()
    assert (b.xmin, b.xmax, b.ymin, b.ymax) == pytest.approx(
        (a.xmin, a.xmax, a.ymin, a.ymax), abs=.001)


@pytest.mark.parametrize("value", [1, 2, 3])
def test_detailed_characters_reach_their_strokes(value):
    def surface(face, u, v):
        return face_plane(face, u, v, 12)
    flat, = cutters("mahjong-characters", value, "+Z", surface, 4.3, .98, 2/3)
    detail, = cutters("mahjong-characters", value, "+Z", surface, 4.3, .98, 2/3,
                      impression="detailed")
    assert detail.isValid()
    # Each character is one glyph layout, with its original separate strokes.
    assert len(detail.Solids()) == len(flat.Solids()) == value
    ys = {1: (0,), 2: (-2.4, 2.4), 3: (-3.6, 0, 3.6)}[value]
    for y in ys:
        assert detail.isInside((0, y, 12-.98+.04), 1e-6)


def test_sculpted_preview_is_the_finished_boundary():
    spec = DesignSpec(BodySpec().slug, "pips", impression="stepped")
    die, groups = project.build_preview_spec(spec)
    assert {name for name, _, _ in groups} >= {"Markings", "Marking floors"}
    assert sum(shape.Area() for _, shape, _ in groups) == pytest.approx(die.Area(), rel=1e-5)
