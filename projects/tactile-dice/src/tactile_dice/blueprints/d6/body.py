"""Composable tactile-die body grammar.

Public choices stay semantic. CAD-facing dimensions remain internal here and
in the shared geometry primitives.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from functools import partial
from itertools import product

import cadquery as cq

from .size_trial import PROFILES
from . import ornaments, patterns
from .surfaces import apply_texture, decorate_face, shoulder_panel
from .fields import count_surface_plane, framed_border, edge_band, edge_space
from .geometry import (
    BALANCED_RADIUS, FACET_BEVEL, FACET_RISE, FACET_ROUNDING,
    surface_profile,
    apply_corner_pockets, apply_corner_buttons,
    apply_edge_channels,
    apply_edge_ribs,
    apply_edge_scallops,
    apply_nested_steps,
    faceted_cube,
    rounded_cube,
)
from .parameters import NESTED_OUTER_DEPTH


BASE_OPTIONS = {
    "balanced": ("Classic", "A familiar die with gently rounded edges."),
    "mochi": ("Mochi", "Soft and plump, like a rice cake."),
    "spherocube": ("Extra round", "Almost a ball, with six flat faces."),
    "faceted": ("Beveled", "Slanted edges give it a cut-stone look."),
    "pillow": ("Pillow", "Gently puffed faces and soft edges."),
    "pebble": ("Pebble", "Smooth and rounded like a river stone."),
    "barrel": ("Barrel", "Faces that curve outwards."),
}

EDGE_OPTIONS = {
    "plain": ("Smooth edges", "Keep the edges of your chosen shape."),
    "channels": ("Channels", "Shallow perimeter grooves."),
    "wide-channels": ("Wide Channels", "Broader, deeper perimeter grooves."),
    "scallops": ("Scallops", "Paired soft scoops along the twelve edges."),
    "ribs": ("Ribs", "Short grooves leave ridges you can trace."),
    "soft-ridges": ("Soft Ridges", "Paired shallow grooves leave a low ridge."),
    **ornaments.EDGES,
}

CORNER_OPTIONS = {
    "plain": ("Smooth corners", "Keep the corners of your chosen shape."),
    "buttons": ("Buttons", "A rounded tip gathered into three folds."),
    "pockets": ("Pockets", "Little scoops just below each tip."),
    **ornaments.CORNERS,
}

COVERAGE_OPTIONS = {
    "full": ("Whole face", "Across the face with smooth space around markings."),
    "border": ("Around the edges", "Four narrow bands around a smooth center."),
}
STRENGTH_OPTIONS = {
    "subtle": ("Light", "A faint pattern."),
    "distinct": ("Medium", "A pattern you can feel easily."),
    "pronounced": ("Deep", "A stronger pattern, shallower than the numbers."),
}

TEXTURE_OPTIONS = {
    "plain": ("None", "Leave the surface as it is."),
    "satin": ("Satin", "Fine linear engraving."),
    "ripples": ("Ripples", "Undulating grooves."),
    "woven": ("Woven", "Alternating broad ribbons."),
    "grain": ("Grain", "Staggered short impressions."),
    "fluted": ("Fluted", "Parallel grooves across the face."),
    "hammered": ("Hammered", "Shallow rounded cups."),
    "linen": ("Linen", "Fine paired threads."),
    "wood-grain": ("Wood grain", "Flowing lines with uneven spacing."),
    "pebbled-leather": ("Pebbled leather", "Irregular rounded pebbles."),
    "honeycomb": ("Honeycomb", "Staggered hexagonal cells."),
    "knurled": ("Knurled", "Diamond lattice."),
    "stippled": ("Stippled", "Small evenly spaced dimples."),
    **patterns.OPTIONS,
}

FACE_OPTIONS = {
    "plain": ("Smooth faces", "Leave the area around the numbers open."),
    "frame": ("Recessed Frame", "One broad rounded groove."),
    "cushioned": ("Cushioned Panel", "A soft rim around the numbers."),
    "contour": ("Contour Frame", "Two rounded grooves, one inside the other."),
    "beveled": ("Beveled Panel", "Sloping sides with clipped corners."),
    "nested": ("Nested Steps", "Two shallow inset face levels."),
}

# Hidden implementation profiles. These are intentionally not CLI controls.
_BASE_BUILDERS = {
    "balanced": partial(rounded_cube, BALANCED_RADIUS),
    "faceted": faceted_cube,

}

_EDGE_BUILDERS = {
    "channels": apply_edge_channels,
    "wide-channels": partial(apply_edge_channels, offsets=(8.1,), width=1.8, depth=0.75),
    # The outer groove starts at 9.1 mm, beyond Classic's 9 mm flat
    # face limit. Preserve the 8.75–9 mm land outside the nested panel.
    "soft-ridges": partial(apply_edge_channels, offsets=(7.7, 9.5), width=0.8, depth=0.55),
}


@dataclass(frozen=True)
class BodySpec:
    """One composable body before number marks are applied."""

    base: str = "balanced"
    edge: str = "plain"
    corner: str = "plain"
    face: str = "plain"
    texture: str = "plain"
    coverage: str = "full"
    strength: str = "distinct"

    @property
    def slug(self) -> str:
        name = f"custom--{self.base}--{self.edge}--{self.corner}--{self.face}"
        if self.texture == "plain":
            return name
        textured = f"{name}--{self.texture}"
        # Previously saved texture-only slugs describe a border.
        if self.coverage == "border" and self.strength == "distinct":
            return textured
        return f"{textured}--{self.coverage}--{self.strength}"

    def as_dict(self) -> dict[str, str]:
        return {
            "base": self.base,
            "edge": self.edge,
            "corner": self.corner,
            "face": self.face,
            "texture": self.texture,
            **({"coverage": self.coverage, "strength": self.strength}
               if self.texture != "plain" else {}),
        }


PRESET_SPECS = {
    "mochi-soft": BodySpec(base="mochi"),
    "spherocube": BodySpec(base="spherocube"),
    "facet": BodySpec(base="faceted"),
    "edge-channel": BodySpec(base="balanced", edge="channels"),
    "corner-pocket": BodySpec(base="balanced", corner="pockets"),
    "nested-steps": BodySpec(base="balanced", face="nested"),
}


def validate_body_spec(spec: BodySpec) -> None:
    if spec.base not in BASE_OPTIONS:
        raise ValueError(f"Unknown shape: {spec.base}")
    if spec.edge not in EDGE_OPTIONS:
        raise ValueError(f"Unknown edge option: {spec.edge}")
    if spec.corner not in CORNER_OPTIONS:
        raise ValueError(f"Unknown corner option: {spec.corner}")
    if spec.coverage not in COVERAGE_OPTIONS or spec.strength not in STRENGTH_OPTIONS:
        raise ValueError("Unknown texture placement or depth")
    if spec.texture == "plain" and (spec.coverage != "full" or spec.strength != "distinct"):
        raise ValueError("Choose a texture before changing texture placement or depth")
    if spec.texture not in TEXTURE_OPTIONS:
        raise ValueError(f"Unknown texture: {spec.texture}")
    if spec.face not in FACE_OPTIONS:
        raise ValueError(f"Unknown face option: {spec.face}")


TRAIT_OPTIONS = dict(base=BASE_OPTIONS, edge=EDGE_OPTIONS, corner=CORNER_OPTIONS,
                    face=FACE_OPTIONS, texture=TEXTURE_OPTIONS)


def public_body_specs():
    """Stream the structural product only for callers that need to enumerate it."""
    for values in product(*TRAIT_OPTIONS.values()):
        yield BodySpec(*values)


def siblings(body, trait):
    for choice in TRAIT_OPTIONS[trait]:
        if trait == "texture" and choice == "plain":
            yield replace(body, texture="plain", coverage="full", strength="distinct")
        else:
            yield replace(body, **{trait: choice})


def custom_body_slug(
    base: str,
    edge: str = "plain",
    corner: str = "plain",
    face: str = "plain",
    texture: str = "plain",
    coverage: str = "full",
    strength: str = "distinct",
) -> str:
    spec = BodySpec(base, edge, corner, face, texture, coverage, strength)
    validate_body_spec(spec)
    return spec.slug


def parse_custom_body_slug(slug: str) -> BodySpec:
    parts = slug.split("--")
    if len(parts) not in (5, 6, 8) or parts[0] != "custom":
        raise ValueError(f"Not a custom tactile-dice body slug: {slug}")
    spec = BodySpec(*parts[1:], coverage="border") if len(parts) == 6 else BodySpec(*parts[1:])
    validate_body_spec(spec)
    return spec


def resolve_body_spec(body_name: str) -> BodySpec:
    if body_name in PRESET_SPECS:
        spec = PRESET_SPECS[body_name]
        validate_body_spec(spec)
        return spec
    return parse_custom_body_slug(body_name)


def build_foundation(spec: BodySpec, profile, *, record=None) -> cq.Shape:
    validate_body_spec(spec)
    # Work in the common 24 mm construction frame until all cuts are complete.
    surface = surface_profile(spec.base, profile.scale)
    body = surface.solid() if surface else _BASE_BUILDERS[spec.base]()

    if record:
        record("Body", body)
    compact = profile.scale < 1
    radius = surface.fillet if surface else BALANCED_RADIUS
    if spec.base == "faceted":
        radius = FACET_BEVEL + FACET_ROUNDING
    space = edge_space(spec.corner, profile.scale, radius)
    cylinder = surface.radius if surface and surface.cylindrical else None
    if edge_band(spec, surface):
        # Beveled has a bowed bevel. Match its diagonal height, not the
        # radius of the spherical corner cap.
        edge_radius = radius
        if spec.base == "faceted":
            edge_radius = (FACET_BEVEL / 2**.5 - FACET_RISE) / (2**.5 - 1)
        body = ornaments.cut_edges(body, spec.edge, profile.scale, edge_radius, space,
                                   cylinder=cylinder)
    elif spec.edge == "scallops":
        body = apply_edge_scallops(body, space.end)
    elif spec.edge == "ribs":
        body = apply_edge_ribs(body, outer=min(6.8, space.end - .55))
    elif (compact and spec.edge in {"channels", "wide-channels"} and surface
          and (surface.radius or surface.fillet > 5)):
        # Ring floors are referenced to the nominal face. Allow for crown
        # sag at the crossing and the earlier roll-off of Extra round.
        wide = spec.edge == "wide-channels"
        body = apply_edge_channels(body, offsets=(8.1 if wide else 7.8,),
                                   width=1.8 if wide else 1.35,
                                   depth=1.2 if wide else 1.05)
    elif spec.edge != "plain":
        body = _EDGE_BUILDERS[spec.edge](body)
    if record and spec.edge != "plain":
        record("Edges", body)
    if spec.corner in ornaments.CORNERS or (spec.corner == "pockets" and surface):
        body = ornaments.cut_corners(body, spec.corner, profile.scale, radius,
                                     cylinder=cylinder)
    elif spec.corner == "pockets":
        body = apply_corner_pockets(body)
    elif spec.corner == "buttons":
        body = apply_corner_buttons(body, profile.scale, radius)
    if record and spec.corner != "plain":
        record("Corners", body)
    interrupted = framed_border(spec)
    if spec.face != "plain" and (surface or interrupted):
        body = shoulder_panel(body, spec.face, surface, interrupted)
    elif spec.face == "nested":
        body = apply_nested_steps(body, outer=16.8) if compact else apply_nested_steps(body)
    elif spec.face != "plain":
        body = decorate_face(body, spec.face, profile.scale)

    if record and spec.face != "plain":
        record("Faces", body)
    return body


def build_body_spec(spec: BodySpec, profile=PROFILES["24"], *, record=None) -> cq.Shape:
    """Unmarked sample. Finished dice measure the markings before adding a border."""
    body = build_foundation(spec, profile, record=record)
    if spec.coverage == "border":
        body = cut_border(body, spec, profile.scale, surface_profile(spec.base, profile.scale), 0.)
        if record:
            record("Texture", body)
    return checked_solid(body, spec)


def checked_solid(body, spec):
    if not body.isValid() or len(body.Solids()) != 1 or len(body.Shells()) != 1:
        raise ValueError(f"Expected one valid die without internal cavities: {spec}")
    return body


def cut_border(body, spec, scale, surface, extent):
    inset = NESTED_OUTER_DEPTH if spec.face == "nested" else 0.
    return apply_texture(body, spec.texture, inset, scale, spec.strength,
                         surface=surface, short=framed_border(spec), extent=extent,
                         inset_band=bool(surface and spec.edge != "plain" and surface.fillet > 5))


def body_spec_label(spec: BodySpec) -> str:
    validate_body_spec(spec)
    base_label = BASE_OPTIONS[spec.base][0]
    labels = [base_label]
    if spec.edge != "plain":
        labels.append(EDGE_OPTIONS[spec.edge][0])
    if spec.corner != "plain":
        labels.append(CORNER_OPTIONS[spec.corner][0])
    if spec.face != "plain":
        labels.append(FACE_OPTIONS[spec.face][0])
    if spec.texture != "plain":
        labels.extend((TEXTURE_OPTIONS[spec.texture][0], COVERAGE_OPTIONS[spec.coverage][0],
                       STRENGTH_OPTIONS[spec.strength][0]))
    return " + ".join(labels)
