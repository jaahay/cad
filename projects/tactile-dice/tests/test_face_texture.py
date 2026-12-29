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
def test_dense_nested_face_has_detail_and_clearance(texture):
    spec = BodySpec(face="nested", texture=texture)
    z = 11.55
    tools = [pip_cutter(face_plane("+Z", 4.3*x, 4.3*y, z), .65,
                        radius=pip_radius(.65, 3.68)) for x, y in PIPS[6]]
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
