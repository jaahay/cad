"""Composable tactile-die body grammar.

Public choices stay semantic. CAD-facing dimensions remain internal here and
in the shared geometry primitives.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import product
from math import sqrt
from functools import cache, partial

import cadquery as cq

from .size_trial import PROFILES
from .surfaces import PANEL_DEPTH, apply_texture, decorate_face
from .geometry import (
    CROWN_CYLINDER_AXES,
    apply_corner_pockets,
    apply_edge_channels,
    apply_edge_ribs,
    apply_edge_scallops,
    apply_nested_steps,
    faceted_cube,
    face_point,
    face_normal,
    face_plane,
    crowned_cube,
    rounded_cube,
)
from .parameters import HALF, NESTED_INNER_DEPTH, NESTED_OUTER_DEPTH


BASE_OPTIONS = {
    "balanced": ("Balanced", "Classic rounded foundation."),
    "mochi": ("Mochi", "Soft rounded foundation."),
    "spherocube": ("Spherocube", "Very round foundation."),
    "faceted": ("Faceted", "Angular foundation with subtly convex bevels."),
    "pillow": ("Pillow", "Soft edges and gently convex faces."),
    "pebble": ("Pebble", "Deeply softened, symmetric rounded body."),
    "barrel": ("Barrel", "Controlled cylindrical face bulging."),
}

EDGE_OPTIONS = {
    "plain": ("Natural edges", "No added edge treatment."),
    "channels": ("Channels", "Shallow perimeter grooves."),
    "wide-channels": ("Wide Channels", "Broader, deeper perimeter grooves."),
    "scallops": ("Scallops", "Paired soft scoops along the twelve edges."),
    "ribs": ("Ribs", "Interrupted rounded nicks leave finger-tracking ribs."),
    "soft-ridges": ("Soft Ridges", "Paired shallow grooves leave a low ridge."),
}

CORNER_OPTIONS = {
    "plain": ("Natural corners", "Keep the base corners."),
    "pockets": ("Pockets", "Scooped corner shoulders with preserved crests."),
}

COVERAGE_OPTIONS = {
    "full": ("Full face", "Across the face with smooth space around markings."),
    "border": ("Border", "Four narrow bands around a smooth center."),
}
STRENGTH_OPTIONS = {
    "subtle": ("Subtle", "Light surface detail."),
    "distinct": ("Distinct", "Medium relief."),
    "pronounced": ("Pronounced", "Deeper relief, still below the number markings."),
}

TEXTURE_OPTIONS = {
    "plain": ("Untextured", "Untextured surface."),
    "satin": ("Satin", "Fine linear engraving."),
    "ripples": ("Ripples", "Undulating grooves."),
    "woven": ("Woven", "Alternating diagonal stitches."),
    "grain": ("Grain", "Staggered short impressions."),
    "fluted": ("Fluted", "Regular transverse flutes."),
    "hammered": ("Hammered", "Shallow rounded cups."),
    "linen": ("Linen", "Alternating warp and weft."),
    "wood-grain": ("Wood grain", "Flowing lines with uneven spacing."),
    "pebbled-leather": ("Pebbled leather", "Irregular rounded pebbles."),
    "honeycomb": ("Honeycomb", "Staggered hexagonal cells."),
    "knurled": ("Knurled", "Diamond lattice."),
    "stippled": ("Stippled", "Small evenly spaced dimples."),
}

FACE_OPTIONS = {
    "plain": ("Natural faces", "Keep the base faces."),
    "frame": ("Recessed Frame", "One broad rounded groove."),
    "cushioned": ("Cushioned Panel", "A softly rolled transition into the count field."),
    "contour": ("Contour Frame", "Two concentric rounded grooves."),
    "beveled": ("Beveled Panel", "Sloping sides with clipped corners."),
    "nested": ("Nested Steps", "Two shallow inset face levels."),
}

# Share crown geometry between body construction and count-center placement.
_CROWN_PROFILES = {
    "pillow": (4.2, 100.0, False),
    "pebble": (6.6, 88.0, False),
    "barrel": (2.8, 65.0, True),
}

# Hidden implementation profiles. These are intentionally not CLI controls.
_BASE_BUILDERS = {
    "balanced": partial(rounded_cube, 3.0),
    "mochi": partial(rounded_cube, 3.8),
    "spherocube": partial(rounded_cube, 5.8),
    "faceted": faceted_cube,
    **{base: partial(crowned_cube, edge, radius, cylindrical=cylindrical)
       for base, (edge, radius, cylindrical) in _CROWN_PROFILES.items()},
}

_EDGE_BUILDERS = {
    "channels": apply_edge_channels,
    "wide-channels": partial(apply_edge_channels, offsets=(8.1,), width=1.8, depth=0.75),
    "scallops": apply_edge_scallops,
    "ribs": apply_edge_ribs,
    # The outer groove starts at 9.1 mm, beyond Balanced's 9 mm flat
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

    def with_finish_of(self, original):
        if self.texture == "plain":
            return self
        return replace(self, coverage=original.coverage, strength=original.strength)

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


def validate_body_spec(spec: BodySpec, *, public: bool = False) -> None:
    if spec.base not in _BASE_BUILDERS:
        raise ValueError(f"Unknown base character: {spec.base}")
    if spec.edge not in EDGE_OPTIONS:
        raise ValueError(f"Unknown edge treatment: {spec.edge}")
    if spec.corner not in CORNER_OPTIONS:
        raise ValueError(f"Unknown corner treatment: {spec.corner}")
    if spec.coverage not in COVERAGE_OPTIONS or spec.strength not in STRENGTH_OPTIONS:
        raise ValueError("Unknown texture coverage or strength")
    if spec.texture == "plain" and (spec.coverage != "full" or spec.strength != "distinct"):
        raise ValueError("Choose a texture before changing coverage or strength")
    if spec.texture not in TEXTURE_OPTIONS:
        raise ValueError(f"Unknown texture: {spec.texture}")
    if spec.texture != "plain" and (
        spec.base not in {"balanced", "faceted"} or spec.face not in {"plain", "nested"}
        or spec.edge not in {"plain", "scallops", "ribs"}
    ):
        raise ValueError("Texture needs a free flat border on Balanced or Faceted")
    if spec.face not in FACE_OPTIONS:
        raise ValueError(f"Unknown face treatment: {spec.face}")

    if spec.face not in {"plain", "nested"} and spec.edge not in {"plain", "scallops", "ribs"}:
        raise ValueError("Panel overlaps the selected perimeter grooves")
    if public:
        if spec.base not in BASE_OPTIONS:
            raise ValueError(f"Base character is not public: {spec.base}")
        # Do not offer edge/corner treatments that have negligible contact
        # with the current rounded or crowned body surface.
        if spec.edge != "plain" and spec.base == "pebble":
            raise ValueError("Pebble is too round for the current edge treatments")
        if spec.edge in {"scallops", "ribs"} and spec.base == "spherocube":
            raise ValueError(f"{spec.edge} needs a more defined physical edge than Spherocube")
        if spec.edge == "soft-ridges" and spec.base in {"spherocube", "pillow", "barrel"}:
            raise ValueError("Soft Ridges need a broad enough flat perimeter")
        if spec.corner == "pockets" and spec.base in {"mochi", "spherocube", "pillow", "pebble", "barrel"}:
            raise ValueError(
                f"{spec.base} is too rounded for a meaningful pocket treatment"
            )
        # The existing nested panel dimensions reach beyond the flat center of
        # the softest bodies and reduce their nominal 24 mm envelope. Keep the
        # treatment off those bases rather than silently retuning its CAD
        # dimensions per combination.
        if spec.face != "plain" and spec.base in {"mochi", "spherocube", "pillow", "pebble", "barrel"}:
            raise ValueError(
                f"{spec.base} is too rounded for the current panel geometry"
            )


def is_public_body_spec(spec: BodySpec) -> bool:
    try:
        validate_body_spec(spec, public=True)
    except ValueError:
        return False
    return True


@cache
def public_body_specs() -> tuple[BodySpec, ...]:
    candidates = (
        BodySpec(base, edge, corner, face, texture)
        for base, edge, corner, face, texture in product(
            BASE_OPTIONS,
            EDGE_OPTIONS,
            CORNER_OPTIONS,
            FACE_OPTIONS, TEXTURE_OPTIONS,
        )
    )
    return tuple(spec for spec in candidates if is_public_body_spec(spec))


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
    validate_body_spec(spec, public=True)
    return spec.slug


def parse_custom_body_slug(slug: str) -> BodySpec:
    parts = slug.split("--")
    if len(parts) not in (5, 6, 8) or parts[0] != "custom":
        raise ValueError(f"Not a custom tactile-dice body slug: {slug}")
    spec = BodySpec(*parts[1:], coverage="border") if len(parts) == 6 else BodySpec(*parts[1:])
    validate_body_spec(spec, public=True)
    return spec


def resolve_body_spec(body_name: str) -> BodySpec:
    if body_name in PRESET_SPECS:
        spec = PRESET_SPECS[body_name]
        validate_body_spec(spec)
        return spec
    return parse_custom_body_slug(body_name)


def count_surface_plane(spec: BodySpec, face: str, u: float, v: float) -> cq.Plane:
    """Tangent frame on the unmarked surface at a legal count center.

    The count centers are inside the flat/crowned count-bearing region and
    the inner nested panel, clear of edge and corner treatments. Compute
    spherical and cylindrical normals from the same crown profiles used
    by the body construction.
    """
    if spec.face == "nested":
        return face_plane(face, u, v, HALF - NESTED_INNER_DEPTH)
    if spec.face in PANEL_DEPTH:
        return face_plane(face, u, v, HALF - PANEL_DEPTH[spec.face])
    if spec.base in _CROWN_PROFILES:
        _, radius, cylindrical = _CROWN_PROFILES[spec.base]
        radial = cq.Vector(*face_point(face, u, v, 0.0))
        if cylindrical:
            axis = cq.Vector(*CROWN_CYLINDER_AXES[face[-1]])
            radial = radial - axis.multiply(radial.dot(axis))
        axial = sqrt(radius * radius - radial.dot(radial))
        normal = radial + cq.Vector(*face_normal(face)).multiply(axial)
        return face_plane(face, u, v, HALF - radius + axial, normal)
    return face_plane(face, u, v, HALF)


def build_body_spec(spec: BodySpec, profile=PROFILES["24"]) -> cq.Shape:
    validate_body_spec(spec)
    # Work in the common 24 mm construction frame until all cuts are complete.
    body = (rounded_cube(profile.mochi_fillet / profile.scale)
            if spec.base == "mochi" else _BASE_BUILDERS[spec.base]())

    compact = profile.scale < 1
    if compact and spec.edge == "ribs" and spec.corner == "pockets":
        # Pocket starts at 7.39. Keep the outer nick below 6.79.
        body = apply_edge_ribs(body, outer=6.15)
    elif compact and spec.edge in {"channels", "wide-channels"} and spec.base in {
        "barrel", "pillow", "spherocube"
    }:
        # Ring floors are referenced to the nominal face. Allow for crown
        # sag at the crossing and the earlier roll-off of Spherocube.
        wide = spec.edge == "wide-channels"
        body = apply_edge_channels(body, offsets=(8.1 if wide else 7.8,),
                                   width=1.8 if wide else 1.35,
                                   depth=1.2 if wide else 1.05)
    elif spec.edge != "plain":
        body = _EDGE_BUILDERS[spec.edge](body)
    if spec.corner == "pockets":
        body = apply_corner_pockets(body)
    if spec.face == "nested":
        body = apply_nested_steps(body, outer=16.8) if compact else apply_nested_steps(body)
    elif spec.face != "plain":
        body = decorate_face(body, spec.face, profile.scale)

    if spec.texture != "plain" and spec.coverage == "border":
        inset = NESTED_OUTER_DEPTH if spec.face == "nested" else 0.0
        body = apply_texture(body, spec.texture, inset, profile.scale, spec.strength)

    if not body.isValid() or len(body.Solids()) != 1:
        raise ValueError(f"Body specification did not produce one valid solid: {spec}")
    return body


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
