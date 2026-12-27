from itertools import product

import pytest

from tactile_dice.blueprints.d6.body import BodySpec, PRESET_SPECS
from tactile_dice.blueprints.d6.design import INTENSITY_SCALES
from tactile_dice.blueprints.d6.geometry import face_point, motif_mark
from tactile_dice.blueprints.d6.motifs import MOTIF_FAMILIES, MOTIF_STYLES
from tactile_dice.blueprints.d6.parameters import (
    BUTTON_HEIGHT, FACE_VALUES, OPPOSITE_FACES, PIP_DEPTH, PIP_OFFSET, PIPS, SIZE,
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

EXPECTED_MARK_STYLES = (
    "pips", "bubbles", "buttons", "paws",
    *(style for family, _, _, _, _ in MOTIF_FAMILIES
      for style in (family, f"recessed-{family}")),
)

# Each outline is checked in both relief modes below. Full-die geometry
# needs one case per motif family rather than a second build of the same
# outline at every relief setting. Keep both modes for the original motifs.
REPRESENTATIVE_MARK_STYLES = (
    *EXPECTED_MARK_STYLES[:8],
    *(f"recessed-{style}" if index % 2 else style
      for index, style in enumerate(
          s for s in EXPECTED_MARK_STYLES[8:] if not s.startswith("recessed-")
      )),
)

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
        "plain", "channels", "wide-channels", "scallops", "ribs", "soft-ridges",
    )
    assert tuple(slug for slug, _, _ in face_options()) == ("plain", "nested")
    assert [label for _, label, _ in body_options()] == [
        "Mochi",
        "Spherocube",
        "Faceted",
        "Edge Channels",
        "Corner Pockets",
        "Nested Steps",
    ]
    assert [label for _, label, _ in mark_options()][:8] == [
        "Recessed pips", "Bubbles", "Buttons", "Paws",
        "Hearts", "Recessed hearts", "Flowers", "Recessed flowers",
    ]
    assert EXPECTED_MARK_STYLES[:8] == (
        "pips", "bubbles", "buttons", "paws",
        "hearts", "recessed-hearts", "flowers", "recessed-flowers",
    )
    assert len({family for family, _, _, _, _ in MOTIF_FAMILIES}) == len(MOTIF_FAMILIES)
    assert len({motif for _, motif, _, _, _ in MOTIF_FAMILIES}) == len(MOTIF_FAMILIES)
    assert [label for _, label, _ in intensity_options()] == [
        "Gentle",
        "Standard",
        "Bold",
    ]
    assert INTENSITY_SCALES["standard"] == 1.0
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
    preset = build_body("corner-pocket")
    composed = build_body(make_custom_body_slug("balanced", corner="pockets"))

    assert preset.isValid()
    assert len(preset.Solids()) == 1
    assert preset.Volume() == pytest.approx(composed.Volume(), rel=1e-10)


@pytest.mark.parametrize("base", ("balanced", "faceted"))
def test_corner_pockets_remove_material_at_all_eight_corners(base: str) -> None:
    plain = build_body(make_custom_body_slug(base)).Solids()[0]
    pocketed = build_body(make_custom_body_slug(base, corner="pockets")).Solids()[0]
    assert pocketed.Volume() < plain.Volume() - 1.0
    for sx, sy, sz in product((-1, 1), repeat=3):
        outer = (sx * 10.5, sy * 10.5, sz * 10.5)
        inner = (sx * 9.9, sy * 9.9, sz * 9.9)
        assert plain.isInside(outer, 1e-6)
        assert not pocketed.isInside(outer, 1e-6)
        assert pocketed.isInside(inner, 1e-6)


def test_faceted_edge_crest_is_unstable_in_both_tipping_directions() -> None:
    body = build_body("facet")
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
    assert len(specs) == 64
    assert {spec.base for spec in specs} == {slug for slug, _, _ in base_options()}
    assert tuple(slug for slug, _, _ in edge_options("pebble")) == ("plain",)
    assert all(spec.edge == "plain" for spec in specs if spec.base == "pebble")
    assert tuple(slug for slug, _, _ in edge_options("spherocube")) == (
        "plain", "channels", "wide-channels",
    )
    assert tuple(slug for slug, _, _ in edge_options("faceted")) == (
        "plain", "channels", "wide-channels", "ribs", "soft-ridges",
    )
    assert tuple(slug for slug, _, _ in edge_options("pillow")) == (
        "plain", "channels", "wide-channels", "scallops", "ribs",
    )
    assert all(
        not (spec.corner == "pockets" and spec.base in {"mochi", "spherocube", "pillow", "pebble", "barrel"})
        for spec in specs
    )
    assert all(
        not (spec.face == "nested" and spec.base in {"mochi", "spherocube", "pillow", "pebble", "barrel"})
        for spec in specs
    )
    assert tuple(slug for slug, _, _ in corner_options("mochi")) == ("plain",)
    assert tuple(slug for slug, _, _ in corner_options("balanced")) == (
        "plain",
        "pockets",
    )
    assert tuple(slug for slug, _, _ in face_options("mochi")) == ("plain",)
    assert tuple(slug for slug, _, _ in face_options("balanced")) == (
        "plain",
        "nested",
    )


# Preserve all original body combinations, then exercise each new
# base/edge pairing once plus decorated corner/face cases. Resolution
# coverage still checks every legal selection without redundant CAD builds.
EDGE_GEOMETRY_SAMPLES = tuple(
    spec for spec in public_custom_body_specs()
    if spec.edge in {"plain", "channels"}
    or (spec.corner == "plain" and spec.face == "plain")
    or (spec.corner == "pockets" and spec.face == "nested"
        and spec.base in {"balanced", "faceted"})
)


@pytest.mark.parametrize("spec", EDGE_GEOMETRY_SAMPLES)
def test_every_public_body_configuration_is_one_valid_nominal_solid(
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
    assert box.xlen == pytest.approx(SIZE, abs=0.01)
    assert box.ylen == pytest.approx(SIZE, abs=0.01)
    assert box.zlen == pytest.approx(SIZE, abs=0.01)
    assert body_label(body_name)
    if spec.edge not in {"plain", "channels"}:
        plain = build_body(make_custom_body_slug(spec.base,
                           corner=spec.corner, face=spec.face))
        assert body.Volume() < plain.Volume() - 0.5, "Edge treatment removes no meaningful material"


@pytest.mark.parametrize("base", ("pillow", "pebble", "barrel"))
def test_new_silhouette_has_crowned_faces_with_clear_count_bearing_area(base):
    body = build_body(make_custom_body_slug(base)).Solids()[0]
    for face in FACE_VALUES:
        assert body.isInside(face_point(face, 0, 0, SIZE / 2 - 0.02), 1e-6)
        # A curved surface recedes away from the center but must still
        # contain the deepest part of a gentle recessed count mark.
        assert not body.isInside(face_point(face, PIP_OFFSET, PIP_OFFSET, SIZE / 2 - 0.05), 1e-6)
        assert body.isInside(
            face_point(face, PIP_OFFSET, PIP_OFFSET, SIZE / 2 - PIP_DEPTH * 0.85 + 0.1),
            1e-6,
        )


@pytest.mark.parametrize(("base", "style", "intensity"), (
    ("pillow", "pips", "gentle"),
    ("pillow", "hearts", "bold"),
    ("pebble", "pips", "gentle"),
    ("pebble", "buttons", "gentle"),
    ("barrel", "recessed-leaves", "gentle"),
    ("barrel", "bunny-faces", "bold"),
))
def test_new_silhouette_composes_with_counts_and_showcase(base, style, intensity):
    body_name = make_custom_body_slug(base)
    die = build_design(body_name, style, intensity)["die"]
    assert die.isValid()
    assert len(die.Solids()) == 1
    solid = die.Solids()[0]
    scale = INTENSITY_SCALES[intensity]
    recessed = style == "pips" or style.startswith("recessed-")
    distance = (SIZE / 2 - PIP_DEPTH * scale + 0.10 if recessed
                else SIZE / 2 + BUTTON_HEIGHT * scale / 2)
    for face, value in FACE_VALUES.items():
        for x, y in PIPS[value]:
            point = face_point(face, PIP_OFFSET * x, PIP_OFFSET * y, distance)
            assert solid.isInside(point, 1e-6) != recessed, (face, x, y)
    # A recessed center mark may shave off the exact tangent point on a
    # crowned face. Nominal body size stays fixed; do not force a false
    # 24.000 mm bounding-box equality on the finished marked die.
    box = die.BoundingBox()
    assert all(SIZE - 0.2 < length < SIZE + 2.1
               for length in (box.xlen, box.ylen, box.zlen))
    showcase = build_showcase_print(die)
    assert showcase.isValid() and len(showcase.Solids()) == 1
    assert showcase.BoundingBox().zmin == pytest.approx(0.0, abs=0.01)


@pytest.mark.parametrize(("base", "edge", "style"), (
    ("balanced", "wide-channels", "pips"),
    ("pillow", "scallops", "hearts"),
    ("barrel", "ribs", "recessed-leaves"),
    ("faceted", "soft-ridges", "bunny-faces"),
))
def test_experimental_edges_compose_with_count_marks_and_showcase(base, edge, style):
    die = build_design(make_custom_body_slug(base, edge=edge), style, "bold")["die"]
    assert die.isValid() and len(die.Solids()) == 1
    solid = die.Solids()[0]
    recessed = style == "pips" or style.startswith("recessed-")
    distance = (SIZE / 2 - PIP_DEPTH * 1.30 + 0.10 if recessed
                else SIZE / 2 + BUTTON_HEIGHT * 1.30 / 2)
    for face, value in FACE_VALUES.items():
        for x, y in PIPS[value]:
            assert solid.isInside(face_point(face, x * PIP_OFFSET, y * PIP_OFFSET, distance),
                                  1e-6) != recessed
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
    assert box.zlen > SIZE


@pytest.mark.parametrize(
    ("spec", "mark_style", "intensity"),
    [(BodySpec(), "pips", "standard"),
     (BodySpec("faceted", "channels"), "recessed-hearts", "bold"),
     (BodySpec("balanced", "plain", "pockets"), "flowers", "gentle"),
     (BodySpec("faceted", "channels", "pockets", "nested"), "recessed-bunny-faces", "gentle"),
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
    if mark_style == "pips" or mark_style.startswith("recessed-"):
        assert all(length == pytest.approx(SIZE, abs=0.01) for length in extents)
    else:
        assert all(SIZE < length < SIZE + 2.1 for length in extents)


def test_default_d6_is_one_valid_24_mm_die() -> None:
    parts = build("d6")
    assert set(parts) == {"die"}

    die = parts["die"]
    assert die.isValid()
    assert len(die.Solids()) == 1

    box = die.BoundingBox()
    assert box.xlen == pytest.approx(SIZE, abs=0.01)
    assert box.ylen == pytest.approx(SIZE, abs=0.01)
    assert box.zlen == pytest.approx(SIZE, abs=0.01)


@pytest.mark.parametrize(
    ("body_name", "mark_style", "intensity"),
    [(EXPECTED_PRESETS[i % len(EXPECTED_PRESETS)], style,
      EXPECTED_INTENSITIES[i % len(EXPECTED_INTENSITIES)])
     for i, style in enumerate(REPRESENTATIVE_MARK_STYLES)],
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

    if mark_style == "pips" or mark_style.startswith("recessed-"):
        assert all(
            length == pytest.approx(SIZE, abs=0.01)
            for length in extents
        )
    else:
        assert all(
            SIZE < length < SIZE + 2.1
            for length in extents
        )

    # A valid solid could still silently omit a mark, e.g. a cutter that
    # never contacts a shaped face. Probe all 21 actual count positions.
    if mark_style in MOTIF_STYLES:
        _, recessed = MOTIF_STYLES[mark_style]
        scale = INTENSITY_SCALES[intensity]
        solid = die.Solids()[0]
        if recessed:
            unmarked = build_body(body_name).Solids()[0]
            distance = SIZE / 2 - PIP_DEPTH * scale + 0.10
        else:
            distance = SIZE / 2 + BUTTON_HEIGHT * scale / 2
        for face, value in FACE_VALUES.items():
            for x, y in PIPS[value]:
                point = face_point(face, x * PIP_OFFSET, y * PIP_OFFSET, distance)
                if recessed:
                    assert unmarked.isInside(point, 1e-6), (face, x, y)
                    assert not solid.isInside(point, 1e-6), (face, x, y)
                else:
                    assert solid.isInside(point, 1e-6), (face, x, y)

    showcase = build_showcase_print(die)
    assert showcase.isValid()
    assert len(showcase.Solids()) == 1
    showcase_box = showcase.BoundingBox()
    assert showcase_box.zmin == pytest.approx(0.0, abs=0.01)
    assert showcase_box.zlen > SIZE


@pytest.mark.parametrize("motif", [motif for _, motif, _, _, _ in MOTIF_FAMILIES])
@pytest.mark.parametrize("recessed", (False, True))
def test_new_motif_is_one_solid_with_space_between_counts(motif, recessed):
    mark = motif_mark("+Z", 0.0, 0.0, motif, 0.65, recessed)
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


@pytest.mark.parametrize("mark_style", ("pips", "bubbles", "buttons", "paws", "hearts", "recessed-hearts"))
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
        assert resolved == dict(body=body.slug, number_style=style, intensity=intensity)
        assert resolve_design("d6", resolved) == resolved


@pytest.mark.parametrize("parameters", [
    {"body": "facet", "base": "mochi"}, {"base": "mochi", "corner": "pockets"},
    {"size": "30"}, {"intensity": "high"}, {"number_style": "unknown"},
])
def test_invalid_design_selection(parameters):
    with pytest.raises(ValueError):
        resolve_design("d6", parameters)
