from itertools import product

import pytest

from tactile_dice.blueprints.d6.body import BodySpec, PRESET_SPECS
from tactile_dice.blueprints.d6.design import INTENSITY_SCALES
from tactile_dice.blueprints.d6.geometry import motif_mark
from tactile_dice.blueprints.d6.parameters import FACE_VALUES, OPPOSITE_FACES, PIP_OFFSET, PIPS, SIZE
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
    "pips",
    "bubbles",
    "buttons",
    "paws",
    "hearts",
    "recessed-hearts",
    "flowers",
    "recessed-flowers",
    "stars",
    "recessed-stars",
    "beans",
    "recessed-beans",
    "shells",
    "recessed-shells",
    "reeds",
    "recessed-reeds",
    "leaves",
    "recessed-leaves",
    "droplets",
    "recessed-droplets",
    "diamonds",
    "recessed-diamonds",
    "fish",
    "recessed-fish",
    "acorns",
    "recessed-acorns",
    "clouds",
    "recessed-clouds",
    "crescents",
    "recessed-crescents",
    "bear-faces",
    "recessed-bear-faces",
    "cat-faces",
    "recessed-cat-faces",
    "bunny-faces",
    "recessed-bunny-faces",
    "puppy-faces",
    "recessed-puppy-faces",
    "fox-faces",
    "recessed-fox-faces",
    "ducklings",
    "recessed-ducklings",
    "whales",
    "recessed-whales",
    "turtles",
    "recessed-turtles",
    "balloons",
    "recessed-balloons",
    "rockets",
    "recessed-rockets",
    "comets",
    "recessed-comets",
    "planets",
    "recessed-planets",
    "novas",
    "recessed-novas",
    "suns",
    "recessed-suns",
    "mountains",
    "recessed-mountains",
    "waves",
    "recessed-waves",
    "flames",
    "recessed-flames",
    "lightning",
    "recessed-lightning",
    "evergreens",
    "recessed-evergreens",
    "feathers",
    "recessed-feathers",
    "mushrooms",
    "recessed-mushrooms",
    "cacti",
    "recessed-cacti",
    "music-notes",
    "recessed-music-notes",
    "chess-knights",
    "recessed-chess-knights",
    "controllers",
    "recessed-controllers",
    "paper-planes",
    "recessed-paper-planes",
    "cameras",
    "recessed-cameras",
    "books",
    "recessed-books",
    "guitars",
    "recessed-guitars",
    "skateboards",
    "recessed-skateboards",
    "compass-arrows",
    "recessed-compass-arrows",
    "hourglasses",
    "recessed-hourglasses",
    "shields",
    "recessed-shields",
    "crystals",
    "recessed-crystals",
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
    )
    assert tuple(slug for slug, _, _ in edge_options()) == ("plain", "channels")
    assert tuple(slug for slug, _, _ in face_options()) == ("plain", "nested")
    assert [label for _, label, _ in body_options()] == [
        "Mochi",
        "Spherocube",
        "Faceted",
        "Edge Channels",
        "Corner Pockets",
        "Nested Steps",
    ]
    assert [label for _, label, _ in mark_options()] == [
        "Recessed pips",
        "Bubbles",
        "Buttons",
        "Paws",
        "Hearts",
        "Recessed hearts",
        "Flowers",
        "Recessed flowers",
        "Stars",
        "Recessed stars",
        "Beans",
        "Recessed beans",
        "Shells",
        "Recessed shells",
        "Reeds",
        "Recessed reeds",
        "Leaves",
        "Recessed leaves",
        "Droplets",
        "Recessed droplets",
        "Diamonds",
        "Recessed diamonds",
        "Fish",
        "Recessed fish",
        "Acorns",
        "Recessed acorns",
        "Clouds",
        "Recessed clouds",
        "Crescents",
        "Recessed crescents",
        "Teddy bears",
        "Recessed teddy bears",
        "Kittens",
        "Recessed kittens",
        "Bunnies",
        "Recessed bunnies",
        "Puppies",
        "Recessed puppies",
        "Foxes",
        "Recessed foxes",
        "Ducklings",
        "Recessed ducklings",
        "Whales",
        "Recessed whales",
        "Turtles",
        "Recessed turtles",
        "Balloons",
        "Recessed balloons",
        "Rockets",
        "Recessed rockets",
        "Comets",
        "Recessed comets",
        "Ringed planets",
        "Recessed ringed planets",
        "Novas",
        "Recessed novas",
        "Suns",
        "Recessed suns",
        "Mountains",
        "Recessed mountains",
        "Waves",
        "Recessed waves",
        "Flames",
        "Recessed flames",
        "Lightning",
        "Recessed lightning",
        "Evergreens",
        "Recessed evergreens",
        "Feathers",
        "Recessed feathers",
        "Mushrooms",
        "Recessed mushrooms",
        "Cacti",
        "Recessed cacti",
        "Music notes",
        "Recessed music notes",
        "Chess knights",
        "Recessed chess knights",
        "Controllers",
        "Recessed controllers",
        "Paper planes",
        "Recessed paper planes",
        "Cameras",
        "Recessed cameras",
        "Books",
        "Recessed books",
        "Guitars",
        "Recessed guitars",
        "Skateboards",
        "Recessed skateboards",
        "Compass arrows",
        "Recessed compass arrows",
        "Hourglasses",
        "Recessed hourglasses",
        "Shields",
        "Recessed shields",
        "Crystals",
        "Recessed crystals",
    ]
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


def test_public_body_grammar_is_bounded_and_meaningful() -> None:
    specs = public_custom_body_specs()
    assert len(specs) == 20
    assert all(spec.base in {"balanced", "mochi", "spherocube", "faceted"} for spec in specs)
    assert all(
        not (spec.corner == "pockets" and spec.base in {"mochi", "spherocube"})
        for spec in specs
    )
    assert all(
        not (spec.face == "nested" and spec.base in {"mochi", "spherocube"})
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


@pytest.mark.parametrize("spec", public_custom_body_specs())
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
     (BodySpec("balanced", "plain", "pockets"), "flowers", "gentle")],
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

    showcase = build_showcase_print(die)
    assert showcase.isValid()
    assert len(showcase.Solids()) == 1
    showcase_box = showcase.BoundingBox()
    assert showcase_box.zmin == pytest.approx(0.0, abs=0.01)
    assert showcase_box.zlen > SIZE


@pytest.mark.parametrize("motif", (
    "heart", "flower", "star", "bean", "shell", "reed", "leaf", "droplet", "diamond",
    "fish", "acorn", "cloud", "crescent",
    "bear", "cat", "bunny", "puppy", "fox", "duckling", "whale", "turtle",
    "balloon", "rocket",
    "comet", "planet", "nova", "sun", "mountain",
    "wave", "flame", "lightning", "evergreen", "feather",
    "mushroom", "cactus", "music-note", "chess-knight", "controller",
    "paper-plane", "camera", "book", "guitar", "skateboard",
    "compass-arrow", "hourglass", "shield", "crystal",
))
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
