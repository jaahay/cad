"""Repository-facing contract for the Tactile Dice project."""

from __future__ import annotations

import cadquery as cq

from .blueprints.d6.body import (
    BASE_OPTIONS,
    CORNER_OPTIONS,
    EDGE_OPTIONS,
    FACE_OPTIONS,
    TEXTURE_OPTIONS, COVERAGE_OPTIONS, STRENGTH_OPTIONS,
    PRESET_SPECS,
    BodySpec,
    body_spec_label,
    build_body_spec,
    custom_body_slug,
    parse_custom_body_slug,
    public_body_specs,
    resolve_body_spec,
)
from .blueprints.d6.design import DesignSpec, INTENSITY_DEPTHS, validate_intensity
from .blueprints.d6.die import MARK_STYLES, finish_die, validate_definition
from .blueprints.d6.motifs import MOTIF_OPTIONS
from .blueprints.d6.face_marks import FACE_MARK_OPTIONS
from .blueprints.d6.size_trial import DEFAULT_SIZE, PROFILES

SIZE_OPTIONS = {
    key: (f"{key} mm", {"16": "Standard (default)", "20": "Large", "24": "Extra large"}[key])
    for key in sorted(PROFILES, key=int)
}

BODY_OPTIONS = {
    "mochi-soft": ("Mochi", "Soft and rounded."),
    "spherocube": ("Spherocube", "Very round and smooth."),
    "facet": ("Faceted", "Crisp angled edges."),
    "edge-channel": ("Edge Channels", "Grooves around the edges."),
    "corner-pocket": ("Corner Pockets", "Scooped corner shoulders with preserved crests."),
    "nested-steps": ("Nested Steps", "Layered tactile faces."),
}

PREVIEW_FACES_ONLY = True

MARK_OPTIONS = {
    "pips": ("Recessed pips", "Classic dice."),
    **MOTIF_OPTIONS,
    **FACE_MARK_OPTIONS,
}

INTENSITY_OPTIONS = {
    "gentle": ("Gentle", "Shallow, subtle impressions."),
    "standard": ("Standard", "The familiar default feel."),
    "bold": ("Bold", "Deep, pronounced impressions."),
}

def blueprints() -> tuple[str, ...]:
    return ("d6",)


def body_options() -> tuple[tuple[str, str, str], ...]:
    """Named presets retained as the quick-start catalog."""
    return tuple(
        (slug, label, description)
        for slug, (label, description) in BODY_OPTIONS.items()
    )


def base_options() -> tuple[tuple[str, str, str], ...]:
    return tuple(
        (slug, label, description)
        for slug, (label, description) in BASE_OPTIONS.items()
    )


def edge_options(base: str | None = None) -> tuple[tuple[str, str, str], ...]:
    options = tuple(
        (slug, label, description)
        for slug, (label, description) in EDGE_OPTIONS.items()
    )
    if base is None:
        return options
    allowed = {spec.edge for spec in public_body_specs() if spec.base == base}
    return tuple(option for option in options if option[0] in allowed)


def corner_options(base: str | None = None, edge: str | None = None) -> tuple[tuple[str, str, str], ...]:
    options = tuple(
        (slug, label, description)
        for slug, (label, description) in CORNER_OPTIONS.items()
    )
    if base is None:
        return options
    allowed = {spec.corner for spec in public_body_specs()
               if spec.base == base and (edge is None or spec.edge == edge)}
    return tuple(option for option in options if option[0] in allowed)


def face_options(base: str | None = None, edge: str | None = None) -> tuple[tuple[str, str, str], ...]:
    options = tuple(
        (slug, label, description)
        for slug, (label, description) in FACE_OPTIONS.items()
    )
    if base is None:
        return options
    allowed = {spec.face for spec in public_body_specs()
               if spec.base == base and (edge is None or spec.edge == edge)}
    return tuple(option for option in options if option[0] in allowed)


def texture_options(**selected):
    allowed = {spec.texture for spec in public_body_specs()
               if all(getattr(spec, key) == value for key, value in selected.items())}
    return tuple((key, *info) for key, info in TEXTURE_OPTIONS.items() if key in allowed)


def mark_options() -> tuple[tuple[str, str, str], ...]:
    return tuple(
        (slug, label, description)
        for slug, (label, description) in MARK_OPTIONS.items()
    )


def intensity_options() -> tuple[tuple[str, str, str], ...]:
    return tuple(
        (slug, label, description)
        for slug, (label, description) in INTENSITY_OPTIONS.items()
    )


def public_custom_body_specs() -> tuple[BodySpec, ...]:
    return public_body_specs()


def make_custom_body_slug(
    base: str,
    edge: str = "plain",
    corner: str = "plain",
    face: str = "plain",
    texture: str = "plain",
    coverage: str = "full",
    strength: str = "distinct",
) -> str:
    return custom_body_slug(base, edge, corner, face, texture, coverage, strength)


def is_body_name(body_name: str) -> bool:
    try:
        resolve_body_spec(body_name)
    except ValueError:
        return False
    return True


def body_label(body_name: str) -> str:
    if body_name in BODY_OPTIONS:
        return BODY_OPTIONS[body_name][0]
    return body_spec_label(parse_custom_body_slug(body_name))


def validate_project() -> None:
    validate_definition()
    if tuple(MARK_OPTIONS) != MARK_STYLES:
        raise ValueError(
            "Tactile Dice number-style metadata must match supported mark styles"
        )
    if tuple(INTENSITY_OPTIONS) != tuple(INTENSITY_DEPTHS):
        raise ValueError(
            "Tactile Dice intensity metadata must match supported intensity presets"
        )
    if tuple(BODY_OPTIONS) != tuple(PRESET_SPECS):
        raise ValueError("Tactile Dice presets must match named body options")


def build_body(body_name: str, size: str = DEFAULT_SIZE) -> cq.Shape:
    validate_project()
    if size not in PROFILES:
        raise ValueError(f"Unsupported die size {size!r}")
    profile = PROFILES[size]
    body = build_body_spec(resolve_body_spec(body_name), profile)
    return body if profile.scale == 1 else body.scale(profile.scale)


def resolve_design(blueprint: str, parameters: dict[str, str]) -> dict[str, str]:
    if blueprint != "d6":
        raise ValueError(f"Unknown tactile-dice blueprint: {blueprint}")
    traits = {"base", "edge", "corner", "face", "texture", "coverage", "strength"}
    if {"coverage", "strength"}.intersection(parameters) and parameters.get("texture", "plain") == "plain":
        raise ValueError("Choose a texture before changing coverage or strength")
    unknown = parameters.keys() - traits - {"body", "number_style", "intensity", "size"}
    if unknown:
        raise ValueError(f"Unknown d6 parameters: {', '.join(sorted(unknown))}")
    if traits.intersection(parameters):
        if "body" in parameters:
            raise ValueError("Choose either a body preset or custom traits")
        body = custom_body_slug(
            parameters.get("base", "balanced"),
            parameters.get("edge", "plain"),
            parameters.get("corner", "plain"),
            parameters.get("face", "plain"),
            parameters.get("texture", "plain"),
            parameters.get("coverage", "full"),
            parameters.get("strength", "distinct"),
        )
    else:
        body = parameters.get("body", "mochi-soft")
    style = parameters.get("number_style", "pips")
    if style not in MARK_OPTIONS:
        raise ValueError(f"Unknown tactile-dice mark style: {style}")
    intensity = parameters.get("intensity", "standard")
    validate_intensity(intensity)
    return DesignSpec(resolve_body_spec(body).slug, style, intensity, parameters.get("size", DEFAULT_SIZE)).as_dict()


def build_design_spec(spec: DesignSpec) -> dict[str, cq.Shape]:
    return build("d6", **spec.as_dict())


def build_design(
    body_name: str,
    mark_style: str,
    intensity: str = "standard",
    size: str = DEFAULT_SIZE,
) -> dict[str, cq.Shape]:
    return build_design_spec(DesignSpec(body_name, mark_style, intensity, size))


def build(blueprint: str, **parameters: str) -> dict[str, cq.Shape]:
    return _build(blueprint, parameters)


def _build(blueprint, parameters, cut=None):
    spec = DesignSpec(**resolve_design(blueprint, parameters))
    body_spec = resolve_body_spec(spec.body)
    validate_project()
    profile = PROFILES[spec.size]
    return {"die": finish_die(build_body_spec(body_spec, profile), body_spec,
                              spec.number_style, spec.intensity, profile, cut=cut)}



def build_preview_spec(spec):
    from .preview import MarkFaces

    tracker = MarkFaces()
    die = _build("d6", spec.as_dict(), cut=tracker.cut)["die"]
    return die, tracker.groups(PROFILES[spec.size].scale)


def quality_report(blueprint: str, parameters: dict[str, str], parts: dict[str, cq.Shape]) -> dict:
    """Report on the finished solid already built for a repository export."""
    from .assessment import screen_die, design_notes

    spec = DesignSpec(**parameters)
    report = screen_die(parts["die"], int(spec.size))
    report["quality_notes"].extend(design_notes(spec))
    return report


def cli_extension():
    from . import application
    return application
