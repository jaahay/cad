"""Check finished surfaces in physical units, including the rounded shoulder."""
import pytest

from tactile_dice import project
from tactile_dice.assessment import design_notes, screen_die
from tactile_dice.blueprints.d6.body import BodySpec
from tactile_dice.blueprints.d6.geometry import surface_profile
from tactile_dice.blueprints.d6.texture import full_face_tools
from tactile_dice.manufacturing import build_showcase_print


@pytest.mark.parametrize("base", ["pillow", "mochi", "barrel", "pebble", "spherocube"])
def test_surface_depth_and_resting_land(base):
    scale = 2/3
    profile = surface_profile(base, scale)
    spec = BodySpec(base, texture="satin")
    relief = full_face_tools(spec, scale, "+Z", [])
    assert relief.isValid()
    if profile.radius:
        assert not relief.isInside((0, 0, 11.98))
    # Probe the centerline of the groove away from the nominal tangent plane.
    plane = profile.plane("+Z", 7.1, 0)
    for depth, expected in ((.20, True), (.24, False)):
        point = plane.origin - plane.zDir.multiply(depth / scale)
        assert relief.isInside(point.toTuple()) == expected


def test_mochi_border_keeps_compact_pip_clearance():
    spec = BodySpec("mochi", texture="fluted", coverage="border")
    solid = project.build_body(spec.slug, "16")
    radius = project.PROFILES["16"].opening / 2
    # Probe beside the outer pip along the center of a flute.
    assert solid.isInside((0, 3.3 + radius + .4, 7.98))
    assert not solid.isInside((0, 8.4 * 2/3, 7.96))


def test_curved_preview_and_rail_use_finished_geometry():
    design = project.DesignSpec(**project.resolve_design(
        "d6", dict(base="pillow", texture="wood-grain", number_style="leaves")))
    die, groups = project.build_preview_spec(design)
    assert [name for name, _, _ in groups] == ["Body", "Texture", "Markings"]
    assert sum(group.Area() for _, group, _ in groups) == pytest.approx(die.Area(), rel=1e-7)
    assert len(screen_die(die, 16)["rest_samples"]) == 26
    supported = build_showcase_print(die, size=16)
    assert supported.isValid() and len(supported.Solids()) == 1


def test_depth_contrast_and_fine_detail_warnings_are_specific():
    def notes(**values):
        design = project.DesignSpec(**project.resolve_design(
            "d6", dict(base="pebble", texture="linen", **values)))
        return " ".join(design_notes(design))

    assert "half" in notes(intensity="gentle", strength="pronounced")
    assert "half" not in notes(intensity="bold", strength="pronounced")
    assert "sliced layers" in notes()
    assert "sliced layers" not in notes(size="24")
