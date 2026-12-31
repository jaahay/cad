from functools import lru_cache
from itertools import product
from math import cos, radians, sqrt

import pytest
import cadquery as cq

from tactile_dice.blueprints.d6.ornaments import EDGES, CORNERS
from tactile_dice.blueprints.d6.body import BodySpec, PRESET_SPECS, count_surface_plane, resolve_body_spec
from tactile_dice.blueprints.d6.design import INTENSITY_DEPTHS
from tactile_dice.blueprints.d6.geometry import face_plane, face_point, motif_cutter, pip_cutter, pip_radius
from tactile_dice.blueprints.d6.motifs import MOTIF_FAMILIES
from tactile_dice.blueprints.d6.face_marks import FACE_MARK_OPTIONS
from tactile_dice.blueprints.d6.parameters import (
    FACE_VALUES, OPPOSITE_FACES, PIP_OFFSET, PIP_OPENING_DIAMETER, PIPS, SIZE,
    HALF, NESTED_INNER_DEPTH,
)
from tactile_dice.manufacturing import (
    build_showcase_print,
    canonical_one_two_edge_midpoint,
    rotate_showcase_point,
)
from tactile_dice.project import (
    base_options,
    blueprints,
    body_label,
    body_options,
    build,
    build_body,
    build_design,
    corner_options,
    edge_options,
    face_options,
    intensity_options,
    make_custom_body_slug,
    mark_options,
    public_custom_body_specs,
    resolve_design,
    validate_project,
)


EXPECTED_PRESETS = (
    "mochi-soft",
    "spherocube",
    "facet",
    "edge-channel",
    "corner-pocket",
    "nested-steps",
)

EXPECTED_MARK_STYLES = ("pips", *(family for family, _, _, _ in MOTIF_FAMILIES),
                        "mahjong-characters", "mahjong-bamboo", "mahjong-circles", "ace")


EXPECTED_INTENSITIES = (
    "gentle",
    "standard",
    "bold",
)


def test_project_contract_and_standard_d6_definition() -> None:
    validate_project()
    assert blueprints() == ("d6",)
    assert tuple(slug for slug, _, _ in body_options()) == EXPECTED_PRESETS
    assert tuple(slug for slug, _, _ in mark_options()) == EXPECTED_MARK_STYLES
    assert tuple(slug for slug, _, _ in intensity_options()) == EXPECTED_INTENSITIES
    assert tuple(slug for slug, _, _ in base_options()) == (
        "balanced",
        "mochi",
        "spherocube",
        "faceted",
        "pillow",
        "pebble",
        "barrel",
    )
    assert tuple(slug for slug, _, _ in edge_options()) == (
        "plain", "channels", "wide-channels", "scallops", "ribs", "soft-ridges", *EDGES,
    )
    assert tuple(slug for slug, _, _ in face_options()) == ("plain", "frame", "cushioned", "contour", "beveled", "nested")
    assert [label for _, label, _ in body_options()] == [
        "Mochi",
        "Extra round",
        "Beveled",
        "Edge Channels",
        "Corner Pockets",
        "Nested Steps",
    ]
    assert [label for _, label, _ in mark_options()][:5] == [
        "Dots", "Paws", "Hearts", "Flowers", "Stars",
    ]
    assert EXPECTED_MARK_STYLES[:5] == ("pips", "paws", "hearts", "flowers", "stars")
    assert len(EXPECTED_MARK_STYLES) == 53
    assert not {"bubbles", "buttons"} & set(EXPECTED_MARK_STYLES)
    assert not any(style.startswith("recessed-") for style in EXPECTED_MARK_STYLES)
    assert len({family for family, _, _, _ in MOTIF_FAMILIES}) == len(MOTIF_FAMILIES)
    assert len({motif for _, motif, _, _ in MOTIF_FAMILIES}) == len(MOTIF_FAMILIES)
    assert [label for _, label, _ in intensity_options()] == [
        "Shallow",
        "Medium",
        "Deep",
    ]
    assert INTENSITY_DEPTHS == {"gentle": 0.65, "standard": 0.90, "bold": 1.15}
    assert set(FACE_VALUES.values()) == set(range(1, 7))
    assert all(FACE_VALUES[a] + FACE_VALUES[b] == 7 for a, b in OPPOSITE_FACES)
    assert all(len(PIPS[value]) == value for value in range(1, 7))


def test_existing_named_bodies_are_presets_on_the_composable_engine() -> None:
    assert PRESET_SPECS == {
        "mochi-soft": BodySpec(base="mochi"),
        "spherocube": BodySpec(base="spherocube"),
        "facet": BodySpec(base="faceted"),
        "edge-channel": BodySpec(base="balanced", edge="channels"),
        "corner-pocket": BodySpec(base="balanced", corner="pockets"),
        "nested-steps": BodySpec(base="balanced", face="nested"),
    }


def test_corner_pockets_preset_is_the_balanced_composition() -> None:
    preset = reference_body("corner-pocket")
    composed = reference_body(make_custom_body_slug("balanced", corner="pockets"))

    assert preset.isValid()
    assert len(preset.Solids()) == 1
    assert preset.Volume() == pytest.approx(composed.Volume(), rel=1e-10)


@pytest.mark.parametrize("base", ("balanced", "faceted"))
def test_corner_pockets_remove_material_without_removing_the_corner_crest(base: str) -> None:
    plain = reference_body(make_custom_body_slug(base)).Solids()[0]
    pocketed = reference_body(make_custom_body_slug(base, corner="pockets")).Solids()[0]
    assert pocketed.Volume() < plain.Volume() - 1.0
    crest = 9 + 3 / sqrt(2) if base == "balanced" else 10.8 + 0.4 / sqrt(2)
    for signs in product((-1, 1), repeat=3):
        for axis in range(3):
            def probe(position, depth):
                point = [sign * (crest - depth / sqrt(2)) for sign in signs]
                point[axis] = signs[axis] * position
                return tuple(point)

            assert plain.isInside(probe(8.18, 0.50), 1e-6)
            assert not pocketed.isInside(probe(8.18, 0.50), 1e-6)
            assert pocketed.isInside(probe(8.18, 0.60), 1e-6)
            # Intact edge contacts on both sides bridge the recess.
            for position in (7.36, 8.99):
                assert pocketed.isInside(probe(position, 0.01), 1e-6)
            # A pocket on the numbered face would resemble another pip.
            face = [sign * 7.9 for sign in signs]
            face[axis] = signs[axis] * 11.99
            assert pocketed.isInside(tuple(face), 1e-6)
        assert pocketed.isInside(tuple(sign * 10.5 for sign in signs), 1e-6)


@pytest.mark.parametrize("base", ("balanced", "faceted"))
@pytest.mark.parametrize("edge, face", (("plain", "plain"), ("scallops", "nested"), ("wide-channels", "nested")))
def test_corner_down_crest_remains_unstable(base, edge, face):
    pocketed = reference_body(make_custom_body_slug(base, edge=edge, corner="pockets", face=face))
    solid = pocketed.Solids()[0]
    crest = 9 + 3 / sqrt(2) if base == "balanced" else 10.8 + 0.4 / sqrt(2)
    for depth, expected in ((0.50, False), (0.60, True)):
        y = crest - depth / sqrt(2)
        assert solid.isInside((8.18, y, y), 1e-6) == expected

    # Both bases are subsets of a rounded cube. For a direction n in
    # one octant its support height is r + (HALF-r) * sum(abs(n)).
    # The diagonal maximizes this bound. Check that each actual corner
    # reaches it, so any tilt lowers the symmetric body's support height.
    radius = 3.0 if base == "balanced" else 2.7
    center_distance = sqrt(3) * (SIZE / 2 - radius)
    tolerance = 0.0001
    for signs in product((-1, 1), repeat=3):
        diagonal = (center_distance + radius - tolerance) / sqrt(3)
        assert solid.isInside(tuple(sign * diagonal for sign in signs), 1e-6)
    assert center_distance * (1 - cos(radians(1))) - tolerance > 0.002


def test_faceted_scallops_cut_the_edge_shoulders_and_preserve_the_crest():
    plain = reference_body("facet").Solids()[0]
    scalloped = reference_body(make_custom_body_slug("faceted", edge="scallops")).Solids()[0]
    # The bevel crest lies at (10.8 + 0.4/sqrt(2)) on each transverse axis.
    # At 0.5 mm inward from that crest the scoop removes material.
    diagonal = 10.8 + 0.4 / sqrt(2)
    for axis in range(3):
        for first, second in product((-1, 1), repeat=2):
            point = [first * (diagonal - 0.5 / sqrt(2)),
                     second * (diagonal - 0.5 / sqrt(2))]
            point.insert(axis, 0.0)
            assert scalloped.isInside(tuple(point), 1e-6)
            for position in (-5.2, 5.2):
                point[axis] = position
                assert plain.isInside(tuple(point), 1e-6)
                assert not scalloped.isInside(tuple(point), 1e-6)


def test_faceted_edge_crest_is_unstable_in_both_tipping_directions() -> None:
    body = reference_body("facet")
    heights = {
        angle: body.rotate((0, 0, 0), (1, 0, 0), angle).BoundingBox().zmax
        for angle in (40, 45, 50)
    }
    # Original chamfer support height plus the 0.4 mm outward arc rise.
    assert heights[45] == pytest.approx((24.0 - 2.4) / 2**0.5 + 0.4, abs=0.01)
    for angle in (40, 50):
        assert heights[angle] < heights[45] - 0.03
    assert heights[40] == pytest.approx(heights[50], abs=0.01)


def test_public_body_grammar_is_bounded_and_meaningful() -> None:
    specs = public_custom_body_specs()
    # Only the 613 combinations with room for texture expand.
    from tactile_dice.blueprints.d6.body import TEXTURE_OPTIONS
    assert sum(spec.texture == "plain" for spec in specs) == 1350
    assert len(specs) == 1350 + 613 * (len(TEXTURE_OPTIONS) - 1)
    assert {spec.base for spec in specs} == {slug for slug, _, _ in base_options()}
    assert tuple(slug for slug, _, _ in edge_options("pebble")) == ("plain",)
    assert all(spec.edge == "plain" for spec in specs if spec.base == "pebble")
    assert tuple(slug for slug, _, _ in edge_options("spherocube")) == (
        "plain", "channels", "wide-channels",
    )
    assert tuple(slug for slug, _, _ in edge_options("faceted")) == (
        "plain", "channels", "wide-channels", "scallops", "ribs", "soft-ridges", *EDGES,
    )
    assert tuple(slug for slug, _, _ in edge_options("pillow")) == (
        "plain", "channels", "wide-channels", "scallops", "ribs", *EDGES,
    )
    assert all(
        not (spec.corner == "pockets" and spec.base in {"mochi", "spherocube", "pillow", "pebble", "barrel"})
        for spec in specs
    )
    assert all(
        not (spec.face == "nested" and spec.base in {"mochi", "spherocube", "pillow", "pebble", "barrel"})
        for spec in specs
    )
    assert tuple(slug for slug, _, _ in corner_options("mochi")) == ("plain", *CORNERS)
    assert tuple(slug for slug, _, _ in corner_options("balanced")) == (
        "plain",
        "pockets", *CORNERS,
    )
    assert tuple(slug for slug, _, _ in face_options("mochi")) == ("plain",)
    assert tuple(slug for slug, _, _ in face_options("balanced")) == (
        "plain",
        "frame", "cushioned", "contour", "beveled", "nested",
    )


# Preserve all original body combinations, then exercise each new
# base/edge pairing once plus decorated corner/face cases. Resolution
# coverage still checks every legal selection without redundant CAD builds.
EDGE_GEOMETRY_SAMPLES = tuple(
    spec for spec in public_custom_body_specs()
    if spec.edge not in EDGES and spec.corner not in CORNERS
    and spec.texture == "plain" and spec.face in {"plain", "nested"} and (spec.edge in {"plain", "channels"}
    or (spec.corner == "plain" and spec.face == "plain")
    or (spec.base == "faceted" and spec.edge == "scallops")
    or (spec.corner == "pockets" and spec.face == "nested"
        and spec.base in {"balanced", "faceted"}))
)


@pytest.mark.parametrize("spec", EDGE_GEOMETRY_SAMPLES)
def test_sampled_body_is_one_valid_nominal_solid(
    spec: BodySpec,
) -> None:
    body_name = make_custom_body_slug(
        spec.base,
        spec.edge,
        spec.corner,
        spec.face,
    )
    body = build_body(body_name)
    assert body.isValid()
    assert len(body.Solids()) == 1
    box = body.BoundingBox()
    assert box.xlen == pytest.approx(16, abs=0.01)
    assert box.ylen == pytest.approx(16, abs=0.01)
    assert box.zlen == pytest.approx(16, abs=0.01)
    assert body_label(body_name)
    if spec.edge not in {"plain", "channels"}:
        plain = build_body(make_custom_body_slug(spec.base,
                           corner=spec.corner, face=spec.face))
        assert body.Volume() < plain.Volume() - 0.15, "The edge detail removes no meaningful material"


@lru_cache(maxsize=None)
def unmarked_reference(body_name):
    return reference_body(body_name).Solids()[0]


def reference_body(body_name):
    return build_body(body_name, size="24")


def assert_local_count_depths(body_name, die, intensity, style="pips"):
    spec = resolve_body_spec(body_name)
    reference = unmarked_reference(body_name)
    solid = die.Solids()[0]
    # Body references use the construction frame. Probe the actual 16 mm
    # solid at independently calculated physical positions and depths.
    scale = 16 / SIZE
    depth = INTENSITY_DEPTHS[intensity] * 0.65 / 0.90
    pitch = PIP_OFFSET
    if spec.base == "mochi" and spec.edge == "plain" and style == "pips":
        pitch = 3.3 / scale
    elif (spec.face != "plain" or spec.texture != "plain"
          or spec.edge in {"channels", "wide-channels", "soft-ridges"}):
        pitch = 4.30
    for face, value in FACE_VALUES.items():
        for x, y in PIPS[value]:
            u, v = pitch * x, pitch * y
            surface = count_surface_plane(spec, face, u, v)
            # Check both the surface prediction and depth along its normal.
            assert reference.isInside(frame_point(surface, z=-0.02), 1e-6)
            assert not reference.isInside(frame_point(surface, z=0.02), 1e-6)
            surface.origin = surface.origin.multiply(scale)
            assert not solid.isInside(frame_point(surface, z=-depth + 0.02), 1e-6)
            assert solid.isInside(frame_point(surface, z=-depth - 0.02), 1e-6)


def frame_point(plane, x=0.0, y=0.0, z=0.0):
    return (plane.origin + plane.xDir.multiply(x) + plane.yDir.multiply(y)
            + plane.zDir.multiply(z)).toTuple()


@pytest.mark.parametrize("base", ("pillow", "pebble", "barrel"))
def test_outer_count_frames_follow_crowned_surface(base):
    spec = BodySpec(base=base)
    body = unmarked_reference(spec.slug)
    # A 1.875 mm tangent footprint on the smallest crown (65 mm)
    # has at most 0.028 mm of sag. Check every face and quadrant against the
    # actual solid, rather than just repeating the analytic formula.
    for face in FACE_VALUES:
        for u, v in product((-PIP_OFFSET, PIP_OFFSET), repeat=2):
            plane = count_surface_plane(spec, face, u, v)
            for x, y in ((1.875, 0), (-1.875, 0), (0, 1.875), (0, -1.875)):
                assert body.isInside(frame_point(plane, x, y, -0.035), 1e-6)
                assert not body.isInside(frame_point(plane, x, y, 0.005), 1e-6)


@pytest.mark.parametrize("base", ("pillow", "pebble", "barrel"))
def test_motif_floor_is_parallel_to_local_tangent(base):
    surface = count_surface_plane(BodySpec(base=base), "+Z", PIP_OFFSET, PIP_OFFSET)
    cutter = motif_cutter("+Z", surface, "heart", 0.65).Solids()[0]
    # Probe several known interior points of the heart outline.
    for x, y in ((0, 0), (0.5, 0), (-0.5, 0), (0, 0.5), (0, -0.5)):
        assert cutter.isInside(frame_point(surface, x, y, -0.63), 1e-6)
        assert not cutter.isInside(frame_point(surface, x, y, -0.67), 1e-6)


@pytest.mark.parametrize("intensity", tuple(INTENSITY_DEPTHS))
def test_pip_opening_is_independent_of_depth(intensity):
    depth = INTENSITY_DEPTHS[intensity]
    radius = pip_radius(depth, PIP_OPENING_DIAMETER)
    cutter = pip_cutter(face_plane("+Z", 0.0, 0.0, SIZE / 2), depth, radius=radius).Solids()[0]
    half_opening = PIP_OPENING_DIAMETER / 2
    assert cutter.isInside((half_opening - 0.02, 0.0, SIZE / 2), 1e-6)
    assert not cutter.isInside((half_opening + 0.02, 0.0, SIZE / 2), 1e-6)


@pytest.mark.parametrize("style", ("pips", "hearts"))
def test_intensity_changes_depth_without_adding_material(style):
    body_name = "nested-steps"
    volumes = []
    for intensity in INTENSITY_DEPTHS:
        die = build_design(body_name, style, intensity)["die"]
        assert_local_count_depths(body_name, die, intensity)
        volumes.append(die.Volume())
    assert build_body(body_name).Volume() > volumes[0] > volumes[1] > volumes[2]


@pytest.mark.parametrize("base", ("pillow", "pebble", "barrel"))
def test_new_silhouette_has_crowned_faces_with_clear_count_bearing_area(base):
    body = reference_body(make_custom_body_slug(base)).Solids()[0]
    for face in FACE_VALUES:
        assert body.isInside(face_point(face, 0, 0, SIZE / 2 - 0.02), 1e-6)
        # A curved surface recedes away from the center but must still
        # contain the deepest part of a gentle recessed count mark.
        assert not body.isInside(face_point(face, PIP_OFFSET, PIP_OFFSET, SIZE / 2 - 0.05), 1e-6)
        assert body.isInside(
            face_point(face, PIP_OFFSET, PIP_OFFSET, SIZE / 2 - INTENSITY_DEPTHS['gentle'] + 0.1),
            1e-6,
        )


@pytest.mark.parametrize(("base", "style", "intensity"), (
    ("pillow", "pips", "gentle"),
    ("pillow", "hearts", "bold"),
    ("pebble", "pips", "gentle"),
    ("pebble", "paws", "gentle"),
    ("barrel", "leaves", "gentle"),
    ("barrel", "bunny-faces", "bold"),
))
def test_new_silhouette_composes_with_counts_and_showcase(base, style, intensity):
    body_name = make_custom_body_slug(base)
    die = build_design(body_name, style, intensity)["die"]
    assert die.isValid()
    assert len(die.Solids()) == 1
    assert_local_count_depths(body_name, die, intensity, style)
    # A recessed center mark may shave off the exact tangent point on a
    # crowned face. Nominal body size stays fixed; do not force a false
    # 16.000 mm bounding-box equality on the finished marked die.
    box = die.BoundingBox()
    assert all(16 - 0.2 < length <= 16 + 0.01
               for length in (box.xlen, box.ylen, box.zlen))
    showcase = build_showcase_print(die)
    assert showcase.isValid() and len(showcase.Solids()) == 1
    assert showcase.BoundingBox().zmin == pytest.approx(0.0, abs=0.01)


@pytest.mark.parametrize(("base", "edge", "style"), (
    ("balanced", "wide-channels", "pips"),
    ("pillow", "scallops", "hearts"),
    ("faceted", "scallops", "pips"),
    ("barrel", "ribs", "leaves"),
    ("faceted", "soft-ridges", "bunny-faces"),
))
def test_experimental_edges_compose_with_count_marks_and_showcase(base, edge, style):
    die = build_design(make_custom_body_slug(base, edge=edge), style, "bold")["die"]
    assert die.isValid() and len(die.Solids()) == 1
    assert_local_count_depths(make_custom_body_slug(base, edge=edge), die, "bold")
    showcase = build_showcase_print(die)
    assert showcase.isValid() and len(showcase.Solids()) == 1
    assert showcase.BoundingBox().zmin == pytest.approx(0.0, abs=0.01)


def test_custom_body_composes_with_existing_number_and_intensity_system() -> None:
    body_name = make_custom_body_slug(
        "faceted",
        "channels",
        "pockets",
        "nested",
    )
    die = build_design(body_name, "paws", "bold")["die"]
    assert die.isValid()
    assert len(die.Solids()) == 1


def test_complex_custom_die_accepts_the_breakaway_showcase_handoff() -> None:
    body_name = make_custom_body_slug(
        "faceted",
        "channels",
        "pockets",
        "nested",
    )
    die = build_design(body_name, "paws", "bold")["die"]
    showcase = build_showcase_print(die)

    assert showcase.isValid()
    assert len(showcase.Solids()) == 1
    box = showcase.BoundingBox()
    assert box.zmin == pytest.approx(0.0, abs=0.01)
    assert box.zlen > 16


@pytest.mark.parametrize(
    ("spec", "mark_style", "intensity"),
    [(BodySpec(), "pips", "standard"),
     (BodySpec("faceted", "channels"), "hearts", "bold"),
     (BodySpec("balanced", "plain", "pockets"), "flowers", "gentle"),
     (BodySpec("faceted", "channels", "pockets", "nested"), "bunny-faces", "gentle"),
     (BodySpec("spherocube", "channels"), "planets", "bold")],
)
def test_custom_design_is_one_valid_nominal_die(
    spec: BodySpec,
    mark_style: str,
    intensity: str,
) -> None:
    body_name = make_custom_body_slug(
        spec.base,
        spec.edge,
        spec.corner,
        spec.face,
    )
    die = build_design(body_name, mark_style, intensity)["die"]

    assert die.isValid()
    assert len(die.Solids()) == 1
    box = die.BoundingBox()
    extents = (box.xlen, box.ylen, box.zlen)
    assert max(extents) - min(extents) < 0.05
    assert all(length == pytest.approx(16, abs=0.01) for length in extents)
    assert_local_count_depths(body_name, die, intensity, mark_style)


def test_default_d6_is_one_valid_16_mm_die() -> None:
    parts = build("d6")
    assert set(parts) == {"die"}

    die = parts["die"]
    assert die.isValid()
    assert len(die.Solids()) == 1

    box = die.BoundingBox()
    assert box.xlen == pytest.approx(16, abs=0.01)
    assert box.ylen == pytest.approx(16, abs=0.01)
    assert box.zlen == pytest.approx(16, abs=0.01)


@pytest.mark.parametrize(
    ("body_name", "mark_style", "intensity"),
    [(EXPECTED_PRESETS[i % len(EXPECTED_PRESETS)], style,
      EXPECTED_INTENSITIES[i % len(EXPECTED_INTENSITIES)])
     for i, style in enumerate(EXPECTED_MARK_STYLES)],
)
def test_representative_preset_is_a_valid_single_die(
    body_name: str,
    mark_style: str,
    intensity: str,
) -> None:
    die = build_design(body_name, mark_style, intensity)["die"]
    assert die.isValid()
    assert len(die.Solids()) == 1

    box = die.BoundingBox()
    extents = (box.xlen, box.ylen, box.zlen)
    assert max(extents) - min(extents) < 0.05

    assert all(length == pytest.approx(16, abs=0.01) for length in extents)
    if mark_style not in FACE_MARK_OPTIONS:
        assert_local_count_depths(body_name, die, intensity, mark_style)
    else:
        assert die.Volume() < build_body(body_name, size="16").Volume()

    showcase = build_showcase_print(die)
    assert showcase.isValid()
    assert len(showcase.Solids()) == 1
    showcase_box = showcase.BoundingBox()
    assert showcase_box.zmin == pytest.approx(0.0, abs=0.01)
    assert showcase_box.zlen > 16


@pytest.mark.parametrize("motif", [motif for _, motif, _, _ in MOTIF_FAMILIES])
def test_motif_cutter_is_one_solid_with_space_between_counts(motif):
    mark = motif_cutter("+Z", face_plane("+Z", 0.0, 0.0, SIZE / 2), motif, 1.15)
    assert mark.isValid()
    assert len(mark.Solids()) == 1
    footprint = mark.BoundingBox()
    # Leave at least one 0.4 mm nozzle width between neighboring marks.
    assert footprint.xlen <= PIP_OFFSET - 0.4
    assert footprint.ylen <= PIP_OFFSET - 0.4
    # The outline includes its center, not a hole at its count location.
    assert mark.Solids()[0].isInside((0.0, 0.0, SIZE / 2), 1e-6)


def test_showcase_rotation_puts_the_one_two_edge_down() -> None:
    edge = rotate_showcase_point(canonical_one_two_edge_midpoint())
    opposite_edge = rotate_showcase_point(
        tuple(-coordinate for coordinate in canonical_one_two_edge_midpoint())
    )

    assert edge[1] == pytest.approx(0.0, abs=1e-9)
    assert edge[2] < 0.0
    assert opposite_edge[1] == pytest.approx(0.0, abs=1e-9)
    assert opposite_edge[2] > 0.0


@pytest.mark.parametrize("mark_style", ("pips", "paws", "hearts"))
def test_standard_intensity_remains_the_default_geometry(mark_style: str) -> None:
    default_die = build_design("mochi-soft", mark_style)["die"]
    standard_die = build_design("mochi-soft", mark_style, "standard")["die"]

    assert default_die.Volume() == pytest.approx(standard_die.Volume(), rel=1e-9)
    default_box = default_die.BoundingBox()
    standard_box = standard_die.BoundingBox()
    assert default_box.xlen == pytest.approx(standard_box.xlen, abs=1e-9)
    assert default_box.ylen == pytest.approx(standard_box.ylen, abs=1e-9)
    assert default_box.zlen == pytest.approx(standard_box.zlen, abs=1e-9)


def test_resolved_identity_and_catalog_without_cad_builds():
    assert resolve_design("d6", {}) == resolve_design("d6", {"base": "mochi"})
    for name, body in PRESET_SPECS.items():
        assert resolve_design("d6", {"body": name}) == resolve_design("d6", body.as_dict())
    for style in EXPECTED_MARK_STYLES:
        assert resolve_design("d6", {"number_style": style}) == resolve_design(
            "d6", {"number_style": style, "intensity": "standard"}
        )
    for body, style, intensity in product(
        public_custom_body_specs(), EXPECTED_MARK_STYLES, EXPECTED_INTENSITIES
    ):
        params = dict(body.as_dict(), number_style=style, intensity=intensity)
        resolved = resolve_design("d6", params)
        assert resolved == dict(body=body.slug, number_style=style, intensity=intensity, size="16")
        assert resolve_design("d6", resolved) == resolved


@pytest.mark.parametrize("parameters", [
    {"body": "facet", "base": "mochi"}, {"base": "mochi", "corner": "pockets"},
    {"size": "30"}, {"intensity": "high"}, {"number_style": "unknown"},
    {"number_style": "bubbles"}, {"number_style": "buttons"}, {"number_style": "recessed-hearts"},
])
def test_invalid_design_selection(parameters):
    with pytest.raises(ValueError):
        resolve_design("d6", parameters)


@pytest.mark.parametrize("face", ("frame", "cushioned", "contour", "beveled"))
def test_panel_preserves_all_counts_and_support(face):
    name = make_custom_body_slug("balanced", face=face, corner="pockets")
    die = build_design(name, "paws", "gentle")["die"]
    assert die.isValid() and len(die.Solids()) == 1
    assert_local_count_depths(name, die, "gentle")
    assert build_showcase_print(die).isValid()
    x = 7.8 if face == "beveled" else 8.3
    assert not die.Solids()[0].isInside((x * 16 / SIZE, 0, 7.97), 1e-6)
    assert die.Solids()[0].isInside((8.9 * 16 / SIZE, 0, 7.97), 1e-6)


@pytest.mark.parametrize("texture", ("satin", "ripples", "woven", "grain", "fluted", "hammered"))
def test_textured_border_preserves_count_field(texture):
    spec = BodySpec("faceted", face="nested", texture=texture, coverage="border")
    body = unmarked_reference(spec.slug)
    assert body.isValid()
    assert body.Volume() < unmarked_reference(BodySpec("faceted", face="nested").slug).Volume() - 1
    for face in FACE_VALUES:
        assert body.isInside(face_point(face, 8.9, 0, 11.99), 1e-6)
    die = build_design(spec.slug, "pips", "bold")["die"]
    assert_local_count_depths(spec.slug, die, "bold")
    assert build_showcase_print(die).isValid()


def test_texture_rejects_occupied_borders():
    for traits in ({"edge": "wide-channels"}, {"edge": "channels"}, {"face": "frame"}):
        with pytest.raises(ValueError, match="smooth face"):
            resolve_design("d6", dict(traits, texture="woven"))


@pytest.mark.parametrize("texture", ("satin", "woven", "grain", "fluted", "hammered"))
def test_neighboring_texture_cutters_leave_a_nozzle_width(texture):
    from tactile_dice.blueprints.d6.surfaces import _strip

    # Each row is ordered by position. Check the actual curved boundaries,
    # including angled stitches and the full spheres used in compound cuts.
    row = _strip(texture)
    assert len(row) >= 2
    for left, right in zip(row, row[1:]):
        assert left.distance(right) >= 0.4 - 1e-6


@pytest.mark.parametrize("size, depth", (("16", 0.65), ("20", 0.8), ("24", 0.9)))
def test_selected_mochi_size_preserves_trial_geometry(size, depth):
    die = build_design("mochi-soft", "pips", size=size)["die"]
    expected = {"16": 3820.845, "20": 7443.292, "24": 12892.630}
    assert die.Volume() == pytest.approx(expected[size], abs=0.1)
    solid = die.Solids()[0]
    floor = int(size) / 2 - depth
    assert solid.isInside((0, 0, floor - 0.02), 1e-6)
    assert not solid.isInside((0, 0, floor + 0.02), 1e-6)


@pytest.mark.parametrize("size, traits", [
    ("16", dict(base="balanced", edge="scallops", corner="pockets",
                face="nested", texture="woven")),
    ("20", dict(base="faceted", face="contour")),
])
def test_small_decorated_dice(size, traits):
    name = make_custom_body_slug(**traits)
    die = build_design(name, "paws", "bold", size=size)["die"]
    assert die.isValid() and len(die.Solids()) == 1
    box = die.BoundingBox()
    assert (box.xlen, box.ylen, box.zlen) == pytest.approx([int(size)] * 3, abs=0.01)
    assert build_showcase_print(die, size=int(size)).isValid()


@pytest.mark.parametrize("scale", (16 / 24, 20 / 24))
def test_compact_texture_clearance(scale):
    from tactile_dice.blueprints.d6.surfaces import _strip

    for texture in ("satin", "woven", "grain", "fluted", "hammered"):
        row = _strip(texture, scale)
        for left, right in zip(row, row[1:]):
            assert left.distance(right) * scale >= 0.4 - 1e-6

@pytest.mark.parametrize("motif", [motif for _, motif, _, _ in MOTIF_FAMILIES])
def test_compact_panel_motif_clearance(motif):
    mark = motif_cutter("+Z", face_plane("+Z", 0, 0, 12), motif, 1.15, limit=1.85)
    box = mark.BoundingBox()
    radius = max(abs(box.xmin), box.xmax, abs(box.ymin), box.ymax)
    assert (4.3 - 2 * radius) * 16 / SIZE >= 0.4 - 1e-5
    assert (6.75 - 4.3 - radius) * 16 / SIZE >= 0.4 - 1e-5


@pytest.mark.parametrize("base", ("pillow", "barrel", "spherocube"))
def test_compact_channel_has_a_recess_at_mid_face(base):
    plain = build_body(BodySpec(base).slug).Solids()[0]
    cut = build_body(BodySpec(base, edge="channels").slug).Solids()[0]
    for face in FACE_VALUES:
        for u, v in ((0, 7.8), (7.8, 0)):
            point = tuple(x * 16 / SIZE for x in face_point(face, u, v, 11.1))
            assert plain.isInside(point, 1e-6)
            assert not cut.isInside(point, 1e-6)


def test_compact_terrace_textures_fit_between_steps():
    from tactile_dice.blueprints.d6.surfaces import _terrace_strip

    for texture in ("satin", "ripples", "woven", "grain", "fluted", "hammered"):
        row = _terrace_strip(texture)
        for cut in row:
            box = cut.BoundingBox()
            assert max(abs(box.ymin), box.ymax) <= 0.56
        for left, right in zip(row, row[1:]):
            assert left.distance(right) * 16 / SIZE >= 0.4 - 1e-6


@pytest.mark.parametrize("style", ("pips", *FACE_MARK_OPTIONS))
def test_preview_faces_partition_canonical_die(style):
    from tactile_dice.project import build_preview_spec, DesignSpec
    spec = DesignSpec("nested-steps", style, size="16")
    preview, groups = build_preview_spec(spec)
    canonical = build_design(spec.body, spec.number_style, spec.intensity, spec.size)["die"]
    assert preview.isValid() and len(preview.Solids()) == 1
    assert preview.Volume() == pytest.approx(canonical.Volume(), rel=1e-8)
    assert [name for name, _, _ in groups] == ["Body", "Faces", "Markings"]
    assert sum(group.Area() for _, group, _ in groups) == pytest.approx(preview.Area(), rel=1e-8)
    assert sum(len(group.Faces()) for _, group, _ in groups) == len(preview.Faces())
    if style in FACE_MARK_OPTIONS:
        assert_special_markings(preview, style, "16")
    if style in ("pips", "mahjong-circles"):
        scale = 16 / SIZE
        floor = (HALF - NESTED_INNER_DEPTH) * scale - 0.65
        u = 1.1 * scale if style == "mahjong-circles" else 0
        cavity = cq.Vertex.makeVertex(*face_point("+Z", u, 0, floor))
        intact = cq.Vertex.makeVertex(*face_point("+Z", 3.5 * scale, 0,
                                                   (HALF - NESTED_INNER_DEPTH) * scale))
        body_group, mark_group = groups[1][1], groups[2][1]
        assert mark_group.distance(cavity) < 1e-6
        assert body_group.distance(cavity) > 0.02
        assert body_group.distance(intact) < 1e-6
        assert mark_group.distance(intact) > 0.02


def assert_special_markings(die, style, size):
    # Nested Steps is a conservative flat counting field. Test semantic
    # face-value geometry rather than relying only on total removed volume.
    scale = int(size) / SIZE
    depth = (HALF - NESTED_INNER_DEPTH) * scale - 0.03
    pitch = 4.3 if scale < 1 else 4.7

    solid = die.Solids()[0]

    def recessed(face, u, v):
        return not solid.isInside(face_point(face, u * scale, v * scale, depth), 1e-6)

    for face, value in FACE_VALUES.items():
        if style == "mahjong-characters":
            samples = {
                1: [(0, 0)],
                2: [(0, 2.4), (0, -2.4)],
                3: [(0, 3.6), (0, 0), (0, -3.6)],
                4: [(-4.8, 0), (4.8, 0), (0, 3.6), (0, -3.6)],
                5: [(0, 3.6), (0, 0.72), (0, -3.6)],
                6: [(0.42, 4.56), (0, 1.8), (-2.82, -2.1), (2.82, -2.1)],
            }
            assert all(recessed(face, u, v) for u, v in samples[value])
            if value == 4:
                assert not recessed(face, -3.6, -1.2)
            elif value == 6:
                assert not recessed(face, 0.84, 2.85)
        elif style == "mahjong-circles":
            for x, y in PIPS[value]:
                assert recessed(face, x * pitch + 1.1, y * pitch)
                assert not recessed(face, x * pitch, y * pitch)
        elif style == "mahjong-bamboo":
            stalk_pitch = min(pitch, 4.5)
            assert all(recessed(face, x * stalk_pitch, y * stalk_pitch)
                       for x, y in PIPS[value])
            if value == 6:
                assert not recessed(face, stalk_pitch, stalk_pitch / 2)
        elif style == "ace":
            if value == 1:
                assert recessed(face, 0, 0)
                assert recessed(face, -1.8, 0.3)
                assert not recessed(face, 0, 1.8)
            else:
                assert all(recessed(face, x * pitch, y * pitch)
                           for x, y in PIPS[value])


@pytest.mark.parametrize("style", FACE_MARK_OPTIONS)
@pytest.mark.parametrize("size", ("20", "24"))
def test_special_markings_on_larger_dice(style, size):
    die = build_design("nested-steps", style, size=size)["die"]
    assert die.isValid() and len(die.Solids()) == 1
    assert_special_markings(die, style, size)


def test_button_choices_follow_the_selected_edge():
    assert [key for key, *_ in corner_options("pillow", "plain")] == ["plain", "buttons", *CORNERS]
    assert [key for key, *_ in corner_options("pillow", "ribs")] == ["plain"]
    with pytest.raises(ValueError, match="smooth edges"):
        make_custom_body_slug("pillow", edge="ribs", corner="buttons")


@pytest.mark.parametrize("size", ["16", "20", "24"])
def test_pillow_button_retains_tip_and_gathers_three_folds(size):
    from math import sin

    shape = build_body(make_custom_body_slug("pillow", corner="buttons"), size)
    scale = int(size) / 24
    center = cq.Vector(7.8, 7.8, 7.8)
    diagonal = cq.Vector(1, 1, 1).normalized()

    def inside(direction, depth):
        return shape.isInside((center.multiply(scale) +
                               direction.multiply(4.2 * scale - depth)).toTuple())

    assert inside(diagonal, .02)
    for axis in range(3):
        along = cq.Vector(*(-2 if i == axis else 1 for i in range(3))).normalized()
        collar = diagonal.multiply(cos(.38)) - along.multiply(sin(.38))
        assert not inside(collar, .22)
        assert inside(collar, .30)
        fold = diagonal.multiply(cos(.62)) + along.multiply(sin(.62))
        assert not inside(fold, .12)
        assert inside(fold, .30)


def test_gathers_remove_material_without_cutting_the_button_or_face():
    from tactile_dice.blueprints.d6.geometry import apply_pillow_buttons, surface_profile

    pillow = surface_profile("pillow", 1).solid()
    collar = apply_pillow_buttons(pillow, 1, folds=False)
    gathered = apply_pillow_buttons(pillow, 1)
    assert gathered.Volume() < collar.Volume() < pillow.Volume()
    for signs in product((-1, 1), repeat=3):
        assert gathered.isInside(tuple(sign * 10.20 for sign in signs))
    # The six's outermost pips and surrounding face field stay clear.
    for face in FACE_VALUES:
        assert gathered.isInside(face_point(face, 6.6, 4.7, 11.6))


def test_barrel_has_all_21_recesses_in_preview_and_step(tmp_path):
    import cadquery as cq
    from tactile_dice import project
    from tactile_dice.blueprints.d6.geometry import surface_profile
    from tactile_dice.blueprints.d6.parameters import FACE_VALUES, PIP_OFFSET, PIPS

    spec = project.DesignSpec(**project.resolve_design("d6", {"base": "barrel", "size": "16"}))
    preview, groups = project.build_preview_spec(spec)
    ink = next(shape for name, shape, _ in groups if name == "Markings")
    path = str(tmp_path / "barrel.step")
    cq.exporters.export(project.build_design_spec(spec)["die"], path)
    imported = cq.importers.importStep(path).val()
    surface = surface_profile("barrel", 1)
    for face, value in FACE_VALUES.items():
        for x, y in PIPS[value]:
            plane = surface.plane(face, x * PIP_OFFSET, y * PIP_OFFSET)
            center = plane.origin.multiply(16 / 24)
            floor = center - plane.zDir.multiply(.65)
            assert ink.distance(cq.Vertex.makeVertex(*floor.toTuple())) < 1e-5, (face, x, y)
            for solid in (preview, imported):
                assert not solid.isInside(center - plane.zDir.multiply(.55)), (face, x, y)
                assert solid.isInside(center - plane.zDir.multiply(.75)), (face, x, y)
