import json
import random
from dataclasses import replace

import pytest

from tactile_dice.blueprints.d6.body import (
    PRESET_SPECS, TEXTURE_OPTIONS, public_body_specs, resolve_body_spec, validate_body_spec,
)
from tactile_dice.blueprints.d6.design import DesignSpec, INTENSITY_DEPTHS
from tactile_dice.blueprints.d6.die import MARK_STYLES
from tactile_dice.blueprints.d6.variations import (
    BODY_TRAITS, FINISH_OPTIONS, TRAITS, available_traits, resolve_trait, variation_specs,
)
from tactile_dice.handoff import (
    BATCH_FORMAT,
    HANDOFF_FORMAT,
    BatchCandidate,
    DesignRef,
    candidate_label,
    copy_plate_stl,
    write_batch_summary,
    write_handoff_manifest,
)


BASELINE = DesignRef(
    spec=DesignSpec("mochi-soft", "hearts", "standard"),
    shape_label="Mochi",
    number_label="Hearts",
    intensity_label="Medium",
)


def test_candidate_labels_scale_beyond_one_letter() -> None:
    assert candidate_label(0) == "A"
    assert candidate_label(25) == "Z"
    assert candidate_label(26) == "AA"
    assert candidate_label(27) == "AB"
    with pytest.raises(ValueError):
        candidate_label(-1)


def visible_traits(spec: DesignSpec) -> dict[str, str]:
    return {
        **resolve_body_spec(spec.body).as_dict(),
        "numbers": spec.number_style,
        "intensity": spec.intensity,
        "size": spec.size,
    }


PUBLIC_SET = frozenset(public_body_specs())


def assert_one_trait_variation(baseline, trait, available):
    original = visible_traits(baseline)
    if trait not in available:
        with pytest.raises(ValueError, match="No compatible alternatives"):
            variation_specs(baseline, trait)
        return
    variants = variation_specs(baseline, trait)
    assert variants[0] == baseline
    assert len(variants) > 1
    assert len({tuple(visible_traits(v).values()) for v in variants}) == len(variants)
    for candidate in variants[1:]:
        visible = visible_traits(candidate)
        # Only texture can reveal or hide the two dependent settings.
        if original.keys() != visible.keys():
            assert trait == "texture"
            assert (original.keys() ^ visible.keys()) == {"coverage", "strength"}
            assert "plain" in (original["texture"], visible["texture"])
        changed = {key for key in original.keys() & visible.keys()
                   if original[key] != visible[key]}
        assert changed == {trait}
        body = resolve_body_spec(candidate.body)
        validate_body_spec(body, public=True)
        assert resolve_body_spec(body.slug) == body
        assert replace(body, coverage="full", strength="distinct") in PUBLIC_SET


def test_body_variations_preserve_marks_and_intensity():
    # All textures use the same compatibility rule. For each structural
    # choice, visit every texture from plain once and test the reverse
    # direction with a decorated baseline. Check the complete set below.
    expected = set()
    for body in public_body_specs():
        if body.texture == "plain":
            expected.add(body)
            baseline = DesignSpec(body.slug, "hearts", "bold")
            if "texture" in available_traits(baseline):
                expected.update(resolve_body_spec(v.body)
                                for v in variation_specs(baseline, "texture"))
        if body.texture in ("plain", "satin"):
            check_body_variations(body.slug)
    assert expected == PUBLIC_SET
    for preset in PRESET_SPECS:
        check_body_variations(preset)


def check_body_variations(body):
    baseline = DesignSpec(body, "hearts", "bold")
    available = available_traits(baseline)
    for trait in (*BODY_TRAITS, *FINISH_OPTIONS):
        assert_one_trait_variation(baseline, trait, available)


@pytest.mark.parametrize("style", MARK_STYLES)
def test_number_variations_offer_every_other_style(style):
    # One decorated body suffices: the number variants preserve the complete
    # body and intensity selection. Avoid repeating this quadratic catalogue
    # comparison for every body and every intensity.
    baseline = DesignSpec("custom--balanced--channels--pockets--nested", style, "gentle")
    variants = variation_specs(baseline, "numbers")
    assert variants[0] == baseline
    assert {candidate.number_style for candidate in variants} == set(MARK_STYLES)
    assert len(variants) == len(MARK_STYLES)
    assert all(v.body == baseline.body and v.intensity == baseline.intensity for v in variants)


@pytest.mark.parametrize("intensity", INTENSITY_DEPTHS)
def test_intensity_variations_preserve_body_and_marks(intensity):
    baseline = DesignSpec("custom--faceted--channels--pockets--nested", "bunny-faces", intensity)
    assert_one_trait_variation(baseline, "intensity", available_traits(baseline))
    assert {v.intensity for v in variation_specs(baseline, "intensity")} == set(INTENSITY_DEPTHS)


def test_availability_preserves_other_traits_and_uses_all_safe_alternatives():
    mochi = BASELINE.spec
    assert available_traits(mochi) == ("base", "edge", "corner", "texture", "numbers", "intensity", "size")
    assert len(variation_specs(mochi, "base")) == 7
    assert len(variation_specs(mochi, "edge")) == 17

    decorated = DesignSpec("custom--balanced--channels--pockets--nested", "paws")
    assert available_traits(decorated) == tuple(t for t in TRAITS if t not in ("texture", "coverage", "strength"))
    assert tuple(v.body for v in variation_specs(decorated, "base")) == (
        decorated.body, "custom--faceted--channels--pockets--nested",
    )
    assert len(variation_specs(decorated, "numbers")) == len(MARK_STYLES)
    assert len(variation_specs(decorated, "intensity")) == 3


def test_surprise_trait_can_be_reproduced_and_only_selects_available_traits() -> None:
    for body in (BASELINE.spec.body, "custom--balanced--channels--pockets--nested"):
        baseline = DesignSpec(body, "hearts")
        first = resolve_trait(baseline, "surprise", random.Random(27))
        second = resolve_trait(baseline, "surprise", random.Random(27))
        assert first == second
        observed = {resolve_trait(baseline, "surprise", random.Random(seed)) for seed in range(100)}
        assert observed == set(available_traits(baseline))


def test_single_handoff_manifest_records_intensity_and_is_neutral(tmp_path) -> None:
    manifest_path = write_handoff_manifest(tmp_path, BASELINE, {"quality_notes": ["Check rests."]})
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))

    assert payload["format"] == HANDOFF_FORMAT
    assert payload["quality_screen"]["quality_notes"] == ["Check rests."]
    assert payload["design"]["body"] == "mochi-soft"
    assert payload["design"]["number_style"] == "hearts"
    assert payload["design"]["intensity"] == "standard"
    assert payload["files"] == {
        "stl": "stl/die.stl",
        "step": "step/die.step",
        "print_stl": "print/showcase.stl",
    }
    assert payload["manufacturing"]["handoff"] == "neutral"
    assert payload["manufacturing"]["recommended_print_file"] == "print/showcase.stl"
    assert payload["manufacturing"]["showcase"]["downward_edge"] == [1, 2]
    assert (
        payload["manufacturing"]["showcase"]["support"]["kind"]
        == "integrated-breakaway-rail"
    )
    post = payload["manufacturing"]["post_processing"]
    assert post["sanding"] == "none-by-default"
    assert "spot-deburr" in post["support_removal"]
    assert post["painting"]["optional"] is True
    assert post["painting"]["recommended_experiments"] == [
        "unpainted",
        "recessed-paint-fill",
    ]
    assert payload["manufacturing"]["slicer_project_generated"] is False
    assert ".3mf" not in manifest_path.read_text(encoding="utf-8")


def test_batch_summary_and_plate_copy_preserve_candidate_identity(tmp_path) -> None:
    handoff_dir = tmp_path / "candidates" / "A"
    source = handoff_dir / "stl" / "die.stl"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"fake-stl")

    plate_stl = copy_plate_stl(source, tmp_path / "plate", "A")
    candidate = BatchCandidate(
        label="A",
        design=BASELINE,
        handoff_dir="candidates/A",
        plate_stl=f"plate/{plate_stl.name}",
        quality_notes=("Check rests.",),
    )

    batch_path, readme_path = write_batch_summary(
        tmp_path,
        BASELINE,
        "surprise",
        "intensity",
        (candidate,),
    )
    payload = json.loads(batch_path.read_text(encoding="utf-8"))

    assert payload["format"] == BATCH_FORMAT
    assert payload["requested_trait"] == "surprise"
    assert payload["varied_trait"] == "intensity"
    assert payload["candidates"][0]["label"] == "A"
    assert payload["candidates"][0]["design"]["intensity"] == "standard"
    assert plate_stl.read_bytes() == b"fake-stl"
    readme = readme_path.read_text(encoding="utf-8")
    assert "Number depth" in readme
    assert "Surprise me" in readme
    assert "A: Check rests." in readme
    assert ".3mf" not in readme


def test_texture_batch_preserves_decorated_baseline():
    baseline = DesignSpec("custom--faceted--scallops--pockets--nested", "paws", "bold")
    variants = variation_specs(baseline, "texture")
    assert [resolve_body_spec(v.body).texture for v in variants] == list(TEXTURE_OPTIONS)
    assert_one_trait_variation(baseline, "texture", available_traits(baseline))


def test_size_batch_preserves_other_traits_and_scales_support(tmp_path):
    baseline = replace(BASELINE.spec, size="20")
    batch = variation_specs(baseline, "size")
    assert [v.size for v in batch] == ["20", "24", "16"]
    assert all(replace(v, size="20") == baseline for v in batch)
    write_handoff_manifest(tmp_path, replace(BASELINE, spec=batch[-1]), {"quality_notes": []})
    payload = json.loads((tmp_path / "manifest.json").read_text())
    assert payload["manufacturing"]["nominal_body_size_mm"] == 16
    assert payload["manufacturing"]["showcase"]["support"]["rail_mm"][0] == 4


@pytest.mark.parametrize("texture", [key for key in TEXTURE_OPTIONS if key != "plain"])
def test_edits_preserve_custom_texture_finish(texture):
    body = replace(resolve_body_spec("custom--balanced--ribs--plain--nested"),
                   texture=texture, coverage="border", strength="subtle")
    check_body_variations(body.slug)
    baseline = DesignSpec(body.slug, "hearts", "bold")
    choices = variation_specs(baseline, "texture")
    smooth = next(v for v in choices if resolve_body_spec(v.body).texture == "plain")
    assert not set(FINISH_OPTIONS).intersection(available_traits(smooth))
