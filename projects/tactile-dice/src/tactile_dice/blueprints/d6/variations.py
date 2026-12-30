"""Compatible one-trait edits shared by exploration and print batches."""

from __future__ import annotations

from dataclasses import replace
import random

from .body import siblings, COVERAGE_OPTIONS, STRENGTH_OPTIONS, public_body_specs, resolve_body_spec
from .design import DesignSpec, INTENSITY_DEPTHS, PROFILES
from .die import MARK_STYLES


BODY_TRAITS = ("base", "edge", "corner", "face", "texture")
FINISH_OPTIONS = {"coverage": COVERAGE_OPTIONS, "strength": STRENGTH_OPTIONS}
TRAITS = (*BODY_TRAITS, *FINISH_OPTIONS, "numbers", "intensity", "size")
TRAIT_LABELS = {
    "base": "Base character",
    "edge": "Edge treatment",
    "corner": "Corner treatment",
    "face": "Face treatment",
    "texture": "Surface texture",
    "coverage": "Texture coverage",
    "strength": "Texture strength",
    "size": "Size",
    "numbers": "Number style",
    "intensity": "Tactile intensity",
}


def _validated_body(baseline):
    body = resolve_body_spec(baseline.body)
    if baseline.number_style not in MARK_STYLES:
        raise ValueError(f"unknown baseline number style: {baseline.number_style}")
    if baseline.intensity not in INTENSITY_DEPTHS:
        raise ValueError(f"unknown baseline intensity: {baseline.intensity}")

    return body


def _variants(baseline: DesignSpec, trait: str) -> tuple[DesignSpec, ...]:
    body = _validated_body(baseline)
    if trait in FINISH_OPTIONS:
        if body.texture == "plain":
            return ()
        return tuple(replace(baseline, body=replace(body, **{trait: value}).slug)
                     for value in FINISH_OPTIONS[trait] if value != getattr(body, trait))
    if trait in BODY_TRAITS:
        return tuple(
            replace(baseline, body=candidate.with_finish_of(body).slug)
            for candidate in siblings(body, trait)
            if getattr(candidate, trait) != getattr(body, trait)
        )
    if trait == "size":
        return tuple(replace(baseline, size=s) for s in PROFILES if s != baseline.size)
    if trait == "numbers":
        return tuple(
            replace(baseline, number_style=style)
            for style in MARK_STYLES if style != baseline.number_style
        )
    if trait == "intensity":
        return tuple(
            replace(baseline, intensity=intensity)
            for intensity in INTENSITY_DEPTHS if intensity != baseline.intensity
        )
    raise ValueError(f"unknown prototype-batch trait: {trait}")


def available_traits(baseline: DesignSpec) -> tuple[str, ...]:
    """Only offer changes with a meaningful, compatible alternative."""
    body = _validated_body(baseline)
    # Check the index without creating every alternative just to show a menu.
    choices = tuple(key for key in BODY_TRAITS if len(siblings(body, key)) > 1)
    if body.texture != "plain":
        choices += tuple(FINISH_OPTIONS)
    return (*choices, "numbers", "intensity", "size")


def resolve_trait(
    baseline: DesignSpec,
    requested_trait: str,
    rng: random.Random | random.SystemRandom | None = None,
) -> str:
    """Resolve an available trait, including the playful surprise option."""
    if requested_trait == "surprise":
        chooser = rng or random.SystemRandom()
        return chooser.choice(available_traits(baseline))
    if requested_trait not in TRAITS:
        raise ValueError(f"unknown prototype-batch trait: {requested_trait}")
    if not _variants(baseline, requested_trait):
        raise ValueError(
            f"No compatible alternatives for {TRAIT_LABELS[requested_trait]} "
            "with this baseline; choose another trait or baseline."
        )
    return requested_trait


def variation_specs(
    baseline: DesignSpec,
    trait: str,
) -> tuple[DesignSpec, ...]:
    """Return baseline-first variants changing exactly one visible trait."""
    variants = _variants(baseline, trait)
    if not variants:
        raise ValueError(
            f"No compatible alternatives for {TRAIT_LABELS[trait]} with this baseline."
        )
    return (baseline, *variants)


def surprise(spec: DesignSpec, rng=None, *, trait=None) -> DesignSpec:
    chooser = rng or random.SystemRandom()
    if trait is not None:
        return chooser.choice(_variants(spec, trait))
    while True:
        candidate = DesignSpec(chooser.choice(public_body_specs()).slug,
                               chooser.choice(MARK_STYLES),
                               chooser.choice(tuple(INTENSITY_DEPTHS)),
                               chooser.choice(tuple(PROFILES)))
        if candidate != spec:
            return candidate
