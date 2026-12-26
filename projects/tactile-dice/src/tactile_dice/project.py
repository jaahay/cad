"""Repository-facing contract for the Tactile Dice project."""

from __future__ import annotations

import cadquery as cq

from .blueprints.d6.body import (
    BASE_OPTIONS,
    CORNER_OPTIONS,
    EDGE_OPTIONS,
    FACE_OPTIONS,
    PRESET_SPECS,
    BodySpec,
    body_spec_label,
    build_body_spec,
    custom_body_slug,
    parse_custom_body_slug,
    public_body_specs,
    resolve_body_spec,
)
from .blueprints.d6.design import DesignSpec, INTENSITY_SCALES, validate_intensity
from .blueprints.d6.die import MARK_STYLES, finish_die, validate_definition


BODY_OPTIONS = {
    "mochi-soft": ("Mochi", "Soft and rounded."),
    "spherocube": ("Spherocube", "Very round and smooth."),
    "facet": ("Faceted", "Crisp angled edges."),
    "edge-channel": ("Edge Channels", "Grooves around the edges."),
    "corner-pocket": ("Corner Pockets", "Scooped corners."),
    "nested-steps": ("Nested Steps", "Layered tactile faces."),
}

MARK_OPTIONS = {
    "pips": ("Recessed pips", "Classic dice."),
    "bubbles": ("Bubbles", "Smooth raised bumps."),
    "buttons": ("Buttons", "Broad flat bumps."),
    "paws": ("Paws", "Chunky raised paw prints."),
    "hearts": ("Hearts", "Soft raised hearts."),
    "recessed-hearts": (
        "Recessed hearts", "Heart-shaped impressions."
    ),
    "flowers": ("Flowers", "Rounded five-petal flowers."),
    "recessed-flowers": (
        "Recessed flowers", "Flower-shaped impressions."
    ),
    "stars": ("Stars", "Rounded five-point stars."),
    "recessed-stars": ("Recessed stars", "Star-shaped impressions."),
    "beans": ("Beans", "Smooth rounded kidney shapes."),
    "recessed-beans": ("Recessed beans", "Smooth bean-shaped impressions."),
    "shells": ("Shells", "Rounded scallop-shell silhouettes."),
    "recessed-shells": ("Recessed shells", "Shell-shaped impressions."),
    "reeds": ("Reeds", "Smooth, gently waisted bamboo-like stems."),
    "recessed-reeds": ("Recessed reeds", "Reed-shaped impressions."),
    "leaves": ("Leaves", "Simple tapered leaf silhouettes."),
    "recessed-leaves": ("Recessed leaves", "Leaf-shaped impressions."),
    "droplets": ("Droplets", "Rounded teardrops."),
    "recessed-droplets": ("Recessed droplets", "Droplet-shaped impressions."),
    "diamonds": ("Diamonds", "Softened diamond silhouettes."),
    "recessed-diamonds": ("Recessed diamonds", "Diamond-shaped impressions."),
    "fish": ("Fish", "Rounded fish silhouettes with broad tails."),
    "recessed-fish": ("Recessed fish", "Fish-shaped impressions."),
    "acorns": ("Acorns", "Smooth shoulders and tapered bases."),
    "recessed-acorns": ("Recessed acorns", "Acorn-shaped impressions."),
    "clouds": ("Clouds", "Soft, continuous cloud outlines."),
    "recessed-clouds": ("Recessed clouds", "Cloud-shaped impressions."),
    "crescents": ("Crescents", "Broad rounded crescent outlines."),
    "recessed-crescents": ("Recessed crescents", "Crescent-shaped impressions."),
    "bear-faces": ("Teddy bears", "Rounded teddy-bear heads with integrated ears."),
    "recessed-bear-faces": ("Recessed teddy bears", "Teddy-bear head impressions."),
    "cat-faces": ("Kittens", "Soft kitten heads with rounded pointed ears."),
    "recessed-cat-faces": ("Recessed kittens", "Kitten head impressions."),
    "bunny-faces": ("Bunnies", "Round bunny heads with broad long ears."),
    "recessed-bunny-faces": ("Recessed bunnies", "Bunny head impressions."),
    "puppy-faces": ("Puppies", "Rounded puppy heads with floppy ears."),
    "recessed-puppy-faces": ("Recessed puppies", "Puppy head impressions."),
    "fox-faces": ("Foxes", "Gentle fox heads with broad cheeks and tapered chins."),
    "recessed-fox-faces": ("Recessed foxes", "Fox head impressions."),
    "ducklings": ("Ducklings", "Rounded duckling silhouettes with a broad beak."),
    "recessed-ducklings": ("Recessed ducklings", "Duckling impressions."),
    "whales": ("Whales", "Smooth whale silhouettes with connected tails."),
    "recessed-whales": ("Recessed whales", "Whale impressions."),
    "turtles": ("Turtles", "Rounded turtle silhouettes with broad flippers."),
    "recessed-turtles": ("Recessed turtles", "Turtle impressions."),
    "balloons": ("Balloons", "Smooth balloon silhouettes with a broad knot."),
    "recessed-balloons": ("Recessed balloons", "Balloon impressions."),
    "rockets": ("Rockets", "Rounded rocket silhouettes with integral fins."),
    "recessed-rockets": ("Recessed rockets", "Rocket impressions."),
    "comets": ("Comets", "Rounded heads and broad sweeping tails."),
    "recessed-comets": ("Recessed comets", "Impressed comets."),
    "planets": ("Ringed planets", "Solid planetary outlines with connected ring tips."),
    "recessed-planets": ("Recessed ringed planets", "Impressed ringed planets."),
    "novas": ("Novas", "Soft four-point celestial sparks."),
    "recessed-novas": ("Recessed novas", "Impressed novas."),
    "suns": ("Suns", "Rounded sunbursts with broad rays."),
    "recessed-suns": ("Recessed suns", "Impressed suns."),
    "mountains": ("Mountains", "Two rounded peaks on a broad base."),
    "recessed-mountains": ("Recessed mountains", "Impressed mountains."),
    "waves": ("Waves", "Single curling wave crests."),
    "recessed-waves": ("Recessed waves", "Impressed waves."),
    "flames": ("Flames", "Rounded flames with a broad single tongue."),
    "recessed-flames": ("Recessed flames", "Impressed flames."),
    "lightning": ("Lightning", "Bold rounded zigzag silhouettes."),
    "recessed-lightning": ("Recessed lightning", "Impressed lightning."),
    "evergreens": ("Evergreens", "Soft layered tree silhouettes with integrated trunks."),
    "recessed-evergreens": ("Recessed evergreens", "Impressed evergreens."),
    "feathers": ("Feathers", "Smooth sweeping feather silhouettes without fine veins."),
    "recessed-feathers": ("Recessed feathers", "Impressed feathers."),
    "mushrooms": ("Mushrooms", "Broad smooth caps and connected stems."),
    "recessed-mushrooms": ("Recessed mushrooms", "Impressed mushrooms."),
    "cacti": ("Cacti", "Rounded upright stems with broad side branches."),
    "recessed-cacti": ("Recessed cacti", "Impressed cacti."),
    "music-notes": ("Music notes", "Single broad-stemmed note silhouettes."),
    "recessed-music-notes": ("Recessed music notes", "Impressed music notes."),
    "chess-knights": ("Chess knights", "Rounded horse-head chess-piece outlines."),
    "recessed-chess-knights": ("Recessed chess knights", "Impressed chess knights."),
    "controllers": ("Controllers", "Rounded gamepad outlines without button clusters."),
    "recessed-controllers": ("Recessed controllers", "Impressed controllers."),
    "paper-planes": ("Paper planes", "Softened folded-plane silhouettes."),
    "recessed-paper-planes": ("Recessed paper planes", "Impressed paper planes."),
    "cameras": ("Cameras", "Classic camera bodies with a raised silhouette at the top."),
    "recessed-cameras": ("Recessed cameras", "Impressed cameras."),
    "books": ("Books", "Open book silhouettes with broad pages."),
    "recessed-books": ("Recessed books", "Impressed books."),
    "guitars": ("Guitars", "Rounded instrument profiles with broad necks."),
    "recessed-guitars": ("Recessed guitars", "Impressed guitars."),
    "skateboards": ("Skateboards", "Rounded deck profiles with connected wheels."),
    "recessed-skateboards": ("Recessed skateboards", "Impressed skateboards."),
    "compass-arrows": ("Compass arrows", "Broad stylized compass pointers."),
    "recessed-compass-arrows": ("Recessed compass arrows", "Impressed compass arrows."),
    "hourglasses": ("Hourglasses", "Smooth waisted hourglass outlines."),
    "recessed-hourglasses": ("Recessed hourglasses", "Impressed hourglasses."),
    "shields": ("Shields", "Rounded shield silhouettes with tapered bases."),
    "recessed-shields": ("Recessed shields", "Impressed shields."),
    "crystals": ("Crystals", "Soft faceted crystal silhouettes."),
    "recessed-crystals": ("Recessed crystals", "Impressed crystals."),
}

INTENSITY_OPTIONS = {
    "gentle": ("Gentle", "Low-profile tactile marks."),
    "standard": ("Standard", "The familiar default feel."),
    "bold": ("Bold", "Extra-pronounced tactile marks."),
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


def edge_options() -> tuple[tuple[str, str, str], ...]:
    return tuple(
        (slug, label, description)
        for slug, (label, description) in EDGE_OPTIONS.items()
    )


def corner_options(base: str | None = None) -> tuple[tuple[str, str, str], ...]:
    options = tuple(
        (slug, label, description)
        for slug, (label, description) in CORNER_OPTIONS.items()
    )
    if base is None:
        return options
    allowed = {spec.corner for spec in public_body_specs() if spec.base == base}
    return tuple(option for option in options if option[0] in allowed)


def face_options(base: str | None = None) -> tuple[tuple[str, str, str], ...]:
    options = tuple(
        (slug, label, description)
        for slug, (label, description) in FACE_OPTIONS.items()
    )
    if base is None:
        return options
    allowed = {spec.face for spec in public_body_specs() if spec.base == base}
    return tuple(option for option in options if option[0] in allowed)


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
) -> str:
    return custom_body_slug(base, edge, corner, face)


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
    if tuple(INTENSITY_OPTIONS) != tuple(INTENSITY_SCALES):
        raise ValueError(
            "Tactile Dice intensity metadata must match supported intensity presets"
        )
    if tuple(BODY_OPTIONS) != tuple(PRESET_SPECS):
        raise ValueError("Tactile Dice presets must match named body options")


def build_body(body_name: str) -> cq.Shape:
    validate_project()
    return build_body_spec(resolve_body_spec(body_name))


def resolve_design(blueprint: str, parameters: dict[str, str]) -> dict[str, str]:
    if blueprint != "d6":
        raise ValueError(f"Unknown tactile-dice blueprint: {blueprint}")
    traits = {"base", "edge", "corner", "face"}
    unknown = parameters.keys() - traits - {"body", "number_style", "intensity"}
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
        )
    else:
        body = parameters.get("body", "mochi-soft")
    style = parameters.get("number_style", "pips")
    if style not in MARK_OPTIONS:
        raise ValueError(f"Unknown tactile-dice mark style: {style}")
    intensity = parameters.get("intensity", "standard")
    validate_intensity(intensity)
    return DesignSpec(resolve_body_spec(body).slug, style, intensity).as_dict()


def build_design_spec(spec: DesignSpec) -> dict[str, cq.Shape]:
    return build("d6", **spec.as_dict())


def build_design(
    body_name: str,
    mark_style: str,
    intensity: str = "standard",
) -> dict[str, cq.Shape]:
    return build_design_spec(DesignSpec(body_name, mark_style, intensity))


def build(blueprint: str, **parameters: str) -> dict[str, cq.Shape]:
    spec = DesignSpec(**resolve_design(blueprint, parameters))
    return {"die": finish_die(build_body(spec.body), spec.number_style, spec.intensity)}
