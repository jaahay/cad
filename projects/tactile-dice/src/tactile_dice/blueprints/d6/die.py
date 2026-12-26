"""Shared d6 semantics and tactile count finishing."""

import cadquery as cq

from .design import intensity_scale, validate_intensity
from .geometry import (
    bubble_sphere,
    button_cylinder,
    motif_mark,
    paw_mark,
    pip_sphere,
)
from .parameters import (
    BUBBLE_HEIGHT,
    BUTTON_HEIGHT,
    FACE_VALUES,
    OPPOSITE_FACES,
    PAW_PAD_HEIGHT,
    PAW_TOE_HEIGHT,
    PIP_DEPTH,
    PIP_OFFSET,
    PIP_SPHERE_RADIUS,
    SIZE,
    PIPS,
)


MOTIF_STYLES = {
    style: (motif, recessed)
    for family, motif in (
        ("hearts", "heart"),
        ("flowers", "flower"),
        ("stars", "star"),
        ("beans", "bean"),
        ("shells", "shell"),
        ("reeds", "reed"),
        ("leaves", "leaf"),
        ("droplets", "droplet"),
        ("diamonds", "diamond"),
        ("fish", "fish"),
        ("acorns", "acorn"),
        ("clouds", "cloud"),
        ("crescents", "crescent"),
        ("bear-faces", "bear"),
        ("cat-faces", "cat"),
        ("bunny-faces", "bunny"),
        ("puppy-faces", "puppy"),
        ("fox-faces", "fox"),
        ("ducklings", "duckling"),
        ("whales", "whale"),
        ("turtles", "turtle"),
        ("balloons", "balloon"),
        ("rockets", "rocket"),
        ("comets", "comet"),
        ("planets", "planet"),
        ("novas", "nova"),
        ("suns", "sun"),
        ("mountains", "mountain"),
        ("waves", "wave"),
        ("flames", "flame"),
        ("lightning", "lightning"),
        ("evergreens", "evergreen"),
        ("feathers", "feather"),
        ("mushrooms", "mushroom"),
        ("cacti", "cactus"),
        ("music-notes", "music-note"),
        ("chess-knights", "chess-knight"),
        ("controllers", "controller"),
        ("paper-planes", "paper-plane"),
        ("cameras", "camera"),
        ("books", "book"),
        ("guitars", "guitar"),
        ("skateboards", "skateboard"),
        ("compass-arrows", "compass-arrow"),
        ("hourglasses", "hourglass"),
        ("shields", "shield"),
        ("crystals", "crystal"),
    )
    for style, recessed in (
        (family, False),
        (f"recessed-{family}", True),
    )
}
MARK_STYLES = ("pips", "bubbles", "buttons", "paws", *MOTIF_STYLES)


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


def cut_pips(
    body: cq.Shape, *, size: float = SIZE, pitch: float = PIP_OFFSET,
    radius: float = PIP_SPHERE_RADIUS, depth: float = PIP_DEPTH,
) -> cq.Shape:
    validate_definition()
    for face, value in FACE_VALUES.items():
        for x, y in PIPS[value]:
            body = body.cut(pip_sphere(
                face, x * pitch, y * pitch, depth, size=size, radius=radius,
            ))
    return body


def _add_face_marks(
    body: cq.Shape,
    face: str,
    value: int,
    mark_style: str,
    tactile_scale: float,
) -> cq.Shape:
    for horizontal, vertical in PIPS[value]:
        u = horizontal * PIP_OFFSET
        v = vertical * PIP_OFFSET

        if mark_style == "bubbles":
            body = body.fuse(
                bubble_sphere(face, u, v, BUBBLE_HEIGHT * tactile_scale)
            )
        elif mark_style == "buttons":
            body = body.fuse(
                button_cylinder(face, u, v, BUTTON_HEIGHT * tactile_scale)
            )
        elif mark_style == "paws":
            body = body.fuse(
                paw_mark(
                    face,
                    u,
                    v,
                    PAW_PAD_HEIGHT * tactile_scale,
                    PAW_TOE_HEIGHT * tactile_scale,
                )
            )
        elif mark_style in MOTIF_STYLES:
            motif, recessed = MOTIF_STYLES[mark_style]

            relief = (
                PIP_DEPTH if recessed else BUTTON_HEIGHT
            ) * tactile_scale

            mark = motif_mark(
                face, u, v, motif, relief, recessed
            )

            body = body.cut(mark) if recessed else body.fuse(mark)
        else:
            raise AssertionError(mark_style)

    return body


def finish_die(
    body: cq.Shape,
    mark_style: str = "pips",
    intensity: str = "standard",
) -> cq.Shape:
    validate_mark_style(mark_style)
    validate_intensity(intensity)
    scale = intensity_scale(intensity)
    if mark_style == "pips":
        return cut_pips(body, depth=PIP_DEPTH * scale)
    validate_definition()

    for face, value in FACE_VALUES.items():
        body = _add_face_marks(body, face, value, mark_style, scale)
    return body
