"""Compatible one-trait edits shared by the Designer menus."""

from __future__ import annotations

from dataclasses import replace
import random

from .body import siblings, COVERAGE_OPTIONS, STRENGTH_OPTIONS, TRAIT_OPTIONS, BodySpec, resolve_body_spec
from .design import DesignSpec, INTENSITY_DEPTHS, PROFILES
from .die import MARK_STYLES
from .impressions import impression_choices


BODY_TRAITS = tuple(TRAIT_OPTIONS)
FINISH_OPTIONS = {"coverage": COVERAGE_OPTIONS, "strength": STRENGTH_OPTIONS}
TRAITS = (*BODY_TRAITS, *FINISH_OPTIONS, "numbers", "impression", "intensity", "size")
TRAIT_LABELS = {
    "base": "Shape",
    "edge": "Edges",
    "corner": "Corners",
    "face": "Faces",
    "texture": "Texture",
    "coverage": "Texture placement",
    "strength": "Texture depth",
    "size": "Size",
    "numbers": "Numbers",
    "impression": "Impression shape",
    "intensity": "Number depth",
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
            replace(baseline, body=candidate.slug)
            for candidate in siblings(body, trait)
            if getattr(candidate, trait) != getattr(body, trait)
        )
    if trait == "size":
        return tuple(replace(baseline, size=s) for s in PROFILES if s != baseline.size)
    if trait == "numbers":
        return tuple(
            replace(baseline, number_style=style,
                    impression="rounded" if baseline.impression == "natural" else baseline.impression)
            for style in MARK_STYLES if style != baseline.number_style
        )
    if trait == "impression":
        return tuple(replace(baseline, impression=key) for key in impression_choices(baseline.number_style)
                     if key != baseline.impression)
    if trait == "intensity":
        return tuple(
            replace(baseline, intensity=intensity)
            for intensity in INTENSITY_DEPTHS if intensity != baseline.intensity
        )
    raise ValueError(f"unknown design trait: {trait}")


def available_traits(baseline: DesignSpec) -> tuple[str, ...]:
    """Only offer changes with a meaningful, compatible alternative."""
    body = _validated_body(baseline)
    choices = BODY_TRAITS
    if body.texture != "plain":
        choices += tuple(FINISH_OPTIONS)
    return (*choices, "numbers", "impression", "intensity", "size")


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
        body = BodySpec(*(chooser.choice(tuple(options)) for options in TRAIT_OPTIONS.values()))
        style = chooser.choice(MARK_STYLES)
        candidate = DesignSpec(body.slug,
                               style,
                               chooser.choice(tuple(INTENSITY_DEPTHS)),
                               chooser.choice(tuple(PROFILES)),
                               chooser.choice(impression_choices(style)))
        if candidate != spec:
            return candidate
