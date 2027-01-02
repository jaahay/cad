"""Shared d6 semantics and recessed count finishing."""

from collections.abc import Callable
from functools import lru_cache

import cadquery as cq

from .texture import DEPTH, full_face_tools
from .body import BodySpec, checked_solid, cut_border
from .fields import count_surface_plane, PANEL_FIELD, marking_extent
from .design import intensity_depth
from .size_trial import PROFILES
from .geometry import surface_profile, face_plane, motif_cutter, pip_cutter, pip_radius
from .motifs import MOTIF_STYLES
from .impressions import canonical_impression, profile_tool
from .face_marks import FACE_MARK_OPTIONS, cutters
from .parameters import CLEARANCE, FACE_VALUES, OPPOSITE_FACES, PIP_OFFSET, PIP_OPENING_DIAMETER, PIPS


MARK_STYLES = ("pips", *MOTIF_STYLES, *FACE_MARK_OPTIONS)


def validate_definition() -> None:
    values = sorted(FACE_VALUES.values())
    if values != [1, 2, 3, 4, 5, 6]:
        raise ValueError(f"FACE_VALUES must contain 1 through 6 exactly once; got {values}")

    for value in range(1, 7):
        if len(PIPS[value]) != value:
            raise ValueError(f"Pip layout for {value} contains {len(PIPS[value])} marks")

    for first, second in OPPOSITE_FACES:
        if FACE_VALUES[first] + FACE_VALUES[second] != 7:
            raise ValueError(f"Opposite faces {first}/{second} do not sum to 7")


def validate_mark_style(mark_style: str) -> None:
    if mark_style not in MARK_STYLES:
        raise ValueError(
            f"Unknown tactile mark style {mark_style!r}; "
            f"choose from: {', '.join(MARK_STYLES)}"
        )


@lru_cache(maxsize=128)
def _local_pip(opening, depth, scale, impression):
    flat = cq.Workplane("XY", origin=(0, 0, -depth)).circle(opening).extrude(depth+1).val()
    return profile_tool(flat, cq.Plane((0, 0, 0)), depth, scale, impression)


def pip_mark(surface, depth, radius, scale, impression):
    if impression in ("natural", "rounded"):
        return pip_cutter(surface, depth, radius=radius)
    opening = (depth * (2*radius-depth))**.5
    return _local_pip(opening, depth, scale, impression).moved(surface.location)


def _cut_counts(
    body: cq.Shape, mark_style: str, depth: float,
    surface_at: Callable[[str, float, float], cq.Plane],
    *, spec: BodySpec, pitch: float, radius: float, limit: float | None, scale: float, impression: str, cut=None, record=None,
) -> cq.Shape:
    validate_definition()
    validate_mark_style(mark_style)
    cut = cut or (lambda body, tool: body.cut(tool))
    layouts = {}
    anchors = {}
    for face, value in FACE_VALUES.items():
        tools = cutters(mark_style, value, face, surface_at, pitch, depth, scale,
                        framed_texture=spec.face != "plain" and spec.texture != "plain",
                        impression=impression)
        if tools is not None:
            layouts[face] = list(tools)
            locations = [(0, 0)] if mark_style == "mahjong-characters" or value == 1 else PIPS[value]
            stalk_pitch = min(pitch, 4.5) if mark_style == "mahjong-bamboo" else pitch
            anchors[face] = [surface_at(face, x*stalk_pitch, y*stalk_pitch).origin for x, y in locations]
            continue
        layouts[face] = []
        anchors[face] = []
        for x, y in PIPS[value]:
            u, v = x * pitch, y * pitch
            surface = surface_at(face, u, v)
            anchors[face].append(surface.origin)
            if mark_style in {"pips", "ace"}:
                cutter = pip_mark(surface, depth, radius, scale, impression)
            else:
                cutter = motif_cutter(face, surface, MOTIF_STYLES[mark_style], depth, limit=limit,
                                      impression=impression, scale=scale)
            layouts[face].append(cutter)
    if spec.coverage == "border":
        opening_radius = (depth * (2 * radius - depth)) ** .5
        extent = marking_extent(layouts, pitch + opening_radius)
        body = cut_border(body, spec, scale, surface_profile(spec.base, scale), extent)
        if record:
            record("Texture", body)
    elif spec.texture != "plain":
        # Cut background first. Only the subsequent count cuts get preview ink.
        surface = surface_profile(spec.base, scale)
        core = (surface.solid(DEPTH[spec.strength] / scale)
                if surface and spec.texture != "hammered" else None)
        for face, markings in layouts.items():
            body = body.cut(full_face_tools(spec, scale, face, markings, core=core,
                                            anchors=anchors[face] if impression != canonical_impression(mark_style, "natural") else None))
        if record:
            record("Texture", body)
    for markings in layouts.values():
        for tool in markings:
            body = cut(body, tool)
    return body


def mark_layout(spec, mark_style, profile):
    """Spacing, pip opening and motif envelope in the 24 mm construction frame."""
    scale = profile.scale
    # Preserve the physical comparison profiles for Mochi pips.
    trial = spec.base == "mochi" and spec.edge == "plain" and mark_style in {"pips", "ace"}
    pitch = profile.pitch / scale if trial else PIP_OFFSET
    opening = profile.opening / scale if trial else PIP_OPENING_DIAMETER
    # Bound spline overshoot and leave a nozzle width both between counts
    # and inside the 6.75 mm half-panel in the construction frame.
    shared_border = spec.coverage == "border" and spec.edge != "plain"
    compact_field = scale < 1 and (
        (spec.texture != "plain" and surface_profile(spec.base, scale) is None)
        or spec.edge in {"channels", "wide-channels", "soft-ridges"})
    if spec.face != "plain" or shared_border or compact_field:
        pitch, opening = 4.30, 3.68
    limit = (pitch - CLEARANCE / scale) / 2 if scale < 1 else None
    if spec.face != "plain" or (spec.coverage == "border" and pitch <= 4.30):
        limit = min(1.85, (pitch - CLEARANCE / scale) / 2, PANEL_FIELD - pitch - CLEARANCE / scale)
    return pitch, opening, limit


def finish_die(
    body: cq.Shape,
    spec: BodySpec,
    mark_style: str = "pips",
    intensity: str = "standard",
    profile=PROFILES["24"],
    *, impression="natural", cut=None, record=None,
) -> cq.Shape:
    scale = profile.scale
    depth = intensity_depth(intensity) * (profile.standard_depth / intensity_depth("standard")) / scale
    pitch, opening, limit = mark_layout(spec, mark_style, profile)
    die = _cut_counts(
        body, mark_style, depth,
        lambda face, u, v: count_surface_plane(spec, face, u, v),
        spec=spec, pitch=pitch, radius=pip_radius(depth, opening), limit=limit, scale=scale, impression=impression, cut=cut, record=record,
    )
    if record:
        record("Markings", die)
    return checked_solid(die if scale == 1 else die.scale(scale), spec)
