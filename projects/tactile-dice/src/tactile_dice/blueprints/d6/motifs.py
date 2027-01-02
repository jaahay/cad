"""Closed, continuous face-local count-mark outlines in millimeters."""

import math


# Each family declares its id, outline, label and description once.
MOTIF_FAMILIES = (
    ("paws", "paw", "Paws", "Broad pad with joined toes."),
    ("hearts", "heart", "Hearts", "Two lobes and a tapered point."),
    ("flowers", "flower", "Flowers", "Five rounded petals."),
    ("stars", "star", "Stars", "Five narrow, rounded tips."),
    ("beans", "bean", "Beans", "Smooth kidney curve."),
    ("shells", "shell", "Shells", "Scalloped fan."),
    ("reeds", "reed", "Reeds", "Bamboo-like stems."),
    ("leaves", "leaf", "Leaves", "Tapered at both ends."),
    ("droplets", "droplet", "Droplets", "Rounded base and a pointed tip."),
    ("diamonds", "diamond", "Diamonds", "Four softened corners."),
    ("fish", "fish", "Fish", "Broad tail joined to the body."),
    ("acorns", "acorn", "Acorns", "Wide shoulders and a tapered base."),
    ("clouds", "cloud", "Clouds", "Soft, uneven billows."),
    ("crescents", "crescent", "Crescents", "Open moon curve."),
    ("bear-faces", "bear", "Teddy bears", "Round ears."),
    ("cat-faces", "cat", "Kittens", "Pointed ears and full cheeks."),
    ("bunny-faces", "bunny", "Bunnies", "Long upright ears."),
    ("puppy-faces", "puppy", "Puppies", "Drooping ears."),
    ("fox-faces", "fox", "Foxes", "Tall ears and a narrow muzzle."),
    ("ducklings", "duckling", "Ducklings", "Small projecting beak."),
    ("whales", "whale", "Whales", "Curved back and tail."),
    ("turtles", "turtle", "Turtles", "Broad shell with flippers."),
    ("balloons", "balloon", "Balloons", "Round top with a tied end."),
    ("rockets", "rocket", "Rockets", "Pointed nose and flared fins."),
    ("comets", "comet", "Comets", "Trailing tail."),
    ("planets", "planet", "Ringed planets", "Wide ring across the middle."),
    ("novas", "nova", "Novas", "Four-pointed burst."),
    ("suns", "sun", "Suns", "Eight rounded rays."),
    ("mountains", "mountain", "Mountains", "Two peaks of different heights."),
    ("waves", "wave", "Waves", "Curling crest."),
    ("flames", "flame", "Flames", "Tapered, rising tongue."),
    ("lightning", "lightning", "Lightning", "Zigzag bolt."),
    ("evergreens", "evergreen", "Evergreens", "Tiered branches."),
    ("feathers", "feather", "Feathers", "Slender, curved plume."),
    ("mushrooms", "mushroom", "Mushrooms", "Wide cap and short stem."),
    ("cacti", "cactus", "Cacti", "Upright arms."),
    ("music-notes", "music-note", "Music notes", "Single note with stem."),
    ("chess-knights", "chess-knight", "Chess knights", "Horse in profile."),
    ("controllers", "controller", "Controllers", "Gamepad with two grips."),
    ("paper-planes", "paper-plane", "Paper planes", "Folded wing."),
    ("cameras", "camera", "Cameras", "Raised top on a broad body."),
    ("books", "book", "Books", "Open pages."),
    ("guitars", "guitar", "Guitars", "Narrow neck and rounded body."),
    ("skateboards", "skateboard", "Skateboards", "Upturned deck and two wheels."),
    ("compass-arrows", "compass-arrow", "Compass arrows", "Directional pointer."),
    ("hourglasses", "hourglass", "Hourglasses", "Pinched waist."),
    ("shields", "shield", "Shields", "Broad top and pointed base."),
    ("crystals", "crystal", "Crystals", "Angular outline."),
    ("snowflakes", "snowflake", "Snowflakes", "Six branching crystalline arms."),
    ("claws", "claw", "Claws", "A curved, tapered furrow."),
)

MOTIF_STYLES = {family: motif for family, motif, _, _ in MOTIF_FAMILIES}

MOTIF_OPTIONS = {
    family: (label, description) for family, _, label, description in MOTIF_FAMILIES
}


def _symmetric_profile(half):
    """Mirror a right-hand contour from the top center to the bottom center."""
    return (*half, *((-x, y) for x, y in reversed(half[1:-1])))


# Curated silhouettes with continuous outlines, no interior holes or
# disconnected details, and broad connections between their features.
_CURATED_OUTLINES = {
    "claw": (
        (-.86, -1.36), (-.99, -.65), (-.86, .18), (-.45, .98),
        (.31, 1.52), (1.26, 1.62), (1.56, 1.43), (1.04, 1.12),
        (.62, .53), (.49, -.14), (.57, -.96), (.31, -1.45),
        (-.29, -1.61),
    ),
    "paw": _symmetric_profile((
        (0, 1.03), (0.20, 1.54), (0.43, 1.82), (0.68, 1.68),
        (0.79, 1.16), (0.92, 0.85), (1.14, 1.25), (1.43, 1.36),
        (1.69, 1.08), (1.71, 0.67), (1.43, 0.29), (1.24, 0.05),
        (1.48, -0.40), (1.45, -0.88), (0.95, -1.35), (0, -1.55),
    )),
    "bear": _symmetric_profile((
        (0, 0.95), (0.48, 0.95), (0.85, 1.12), (0.85, 1.52),
        (1.15, 1.75), (1.53, 1.60), (1.72, 1.27), (1.58, 0.94),
        (1.38, 0.73), (1.65, 0.30), (1.68, -0.30), (1.37, -0.83),
        (0.80, -1.18), (0, -1.30),
    )),
    "cat": _symmetric_profile((
        (0, 0.82), (0.60, 0.91), (1.18, 1.60), (1.37, 1.57),
        (1.52, 1.20), (1.55, 0.55), (1.78, 0.12), (1.65, -0.51),
        (1.12, -1.00), (0.55, -1.17), (0, -1.20),
    )),
    "bunny": _symmetric_profile((
        (0, 0.40), (0.33, 0.50), (0.38, 1.22), (0.51, 1.77),
        (0.70, 1.88), (0.90, 1.72), (1.02, 1.17), (0.92, 0.49),
        (1.31, 0.10), (1.42, -0.38), (1.17, -0.88), (0.70, -1.26),
        (0, -1.40),
    )),
    "puppy": _symmetric_profile((
        (0, 1.30), (0.55, 1.28), (0.98, 1.06), (1.48, 1.04),
        (1.75, 0.71), (1.84, 0.15), (1.72, -0.42), (1.44, -0.60),
        (1.24, -0.28), (1.07, -0.76), (0.65, -1.14), (0, -1.26),
    )),
    "fox": _symmetric_profile((
        (0, 0.75), (0.48, 0.79), (1.10, 1.70), (1.32, 1.62),
        (1.45, 0.90), (1.40, 0.50), (1.75, 0.15), (1.60, -0.19),
        (0.95, -0.65), (0.48, -1.00), (0, -1.30),
    )),
    "duckling": (
        (0.55, 1.52), (1.00, 1.50), (1.30, 1.18), (1.30, 0.83),
        (1.66, 0.76), (1.82, 0.55), (1.66, 0.37), (1.25, 0.33),
        (1.10, 0), (1.48, -0.40), (1.12, -0.95), (0.45, -1.20),
        (-0.45, -1.20), (-1.27, -0.85), (-1.67, -0.38), (-1.80, 0.18),
        (-1.60, 0.32), (-1.12, 0.08), (-0.56, 0.15), (-0.15, 0.50),
        (0.12, 1.12),
    ),
    "whale": (
        (-1.85, 0.05), (-1.65, 0.65), (-1.05, 0.95), (-0.25, 0.91),
        (0.45, 0.63), (0.90, 0.35), (1.18, 0.50), (1.42, 0.90),
        (1.75, 0.90), (1.81, 0.60), (1.63, 0.25), (1.82, -0.02),
        (1.70, -0.32), (1.36, -0.26), (1.15, -0.20), (0.74, -0.51),
        (0.24, -0.73), (-0.43, -0.95), (-1.08, -0.85), (-1.65, -0.45),
    ),
    "turtle": _symmetric_profile((
        (0, 1.85), (0.33, 1.73), (0.48, 1.45), (0.36, 1.15),
        (0.85, 1.04), (1.35, 1.38), (1.60, 1.15), (1.38, 0.76),
        (1.55, 0.31), (1.47, -0.21), (1.26, -0.58), (1.54, -0.99),
        (1.32, -1.28), (0.91, -1.02), (0.40, -1.30), (0, -1.65),
    )),
    "balloon": _symmetric_profile((
        (0, 1.75), (0.75, 1.58), (1.22, 1.12), (1.28, 0.40),
        (1.03, -0.25), (0.65, -0.70), (0.35, -1.03),
        (0.43, -1.45), (0.23, -1.57), (0, -1.57),
    )),
    "rocket": _symmetric_profile((
        (0, 1.80), (0.38, 1.50), (0.68, 0.95), (0.79, 0.30),
        (0.78, -0.40), (1.35, -0.85), (1.42, -1.35), (1.10, -1.46),
        (0.72, -1.22), (0.52, -1.36), (0, -1.45),
    )),
    # Celestial, outdoor, hobby and graphic silhouettes.
    "comet": (
        (1.60, -0.10), (1.80, -0.60), (1.60, -1.20), (0.90, -1.65),
        (0.30, -1.62), (-0.10, -1.25), (-0.30, -0.80), (-0.70, -0.25),
        (-1.40, 0.60), (-1.75, 1.45), (-1.50, 1.62), (-0.55, 0.95),
        (0.30, 0.50), (1.10, 0.40),
    ),
    "planet": (
        (0.00, 1.55), (0.82, 1.22), (1.15, 0.65), (1.70, 0.60),
        (1.83, 0.32), (1.66, 0.02), (1.17, -0.30), (1.00, -0.90),
        (0.55, -1.38), (0.00, -1.55), (-0.82, -1.22), (-1.15, -0.65),
        (-1.70, -0.60), (-1.83, -0.32), (-1.66, -0.02), (-1.17, 0.30),
        (-1.00, 0.90), (-0.55, 1.38),
    ),
    "nova": _symmetric_profile((
        (0.00, 1.85), (0.22, 1.65), (0.48, 0.65), (1.50, 0.22),
        (1.85, 0.00), (1.50, -0.22), (0.48, -0.65), (0.22, -1.65),
        (0.00, -1.85),
    )),
    "mountain": (
        (-1.80, -0.95), (-1.62, -0.40), (-0.75, 1.35), (-0.55, 1.45),
        (-0.32, 1.10), (0.37, 0.00), (0.78, 0.73), (1.00, 0.80),
        (1.20, 0.44), (1.83, -0.88), (1.68, -1.20), (0.00, -1.25),
        (-1.65, -1.20),
    ),
    "wave": (
        (-1.78, -0.95), (-1.70, -0.40), (-1.35, 0.35), (-0.80, 0.95),
        (-0.10, 1.35), (0.55, 1.42), (1.10, 1.10), (1.32, 0.60),
        (1.22, 0.24), (0.90, 0.42), (0.52, 0.45), (0.26, 0.18),
        (0.30, -0.15), (0.76, -0.40), (1.50, -0.43), (1.78, -0.58),
        (1.72, -1.02), (1.40, -1.20), (-1.50, -1.20),
    ),
    "flame": (
        (0.20, 1.80), (0.50, 1.55), (0.64, 0.87), (1.15, 0.45),
        (1.55, -0.10), (1.47, -0.73), (1.00, -1.18), (0.40, -1.40),
        (-0.45, -1.42), (-1.15, -1.04), (-1.53, -0.40), (-1.45, 0.23),
        (-1.02, 0.80), (-0.72, 0.90), (-0.65, 0.46), (-0.35, 0.68),
        (-0.02, 1.13),
    ),
    "lightning": (
        (0.50, 1.80), (-1.25, 0.35), (-1.20, 0.02), (-0.35, 0.00),
        (-0.65, -1.45), (-0.42, -1.65), (0.95, -0.35), (1.12, 0.05),
        (0.25, 0.12), (0.73, 1.58),
    ),
    "evergreen": _symmetric_profile((
        (0.00, 1.80), (0.22, 1.60), (0.85, 0.72), (0.67, 0.60),
        (1.27, -0.05), (1.05, -0.13), (1.65, -0.80), (1.50, -1.05),
        (0.42, -1.05), (0.36, -1.50), (0.00, -1.58),
    )),
    "feather": (
        (0.95, 1.76), (1.50, 1.45), (1.60, 0.90), (1.35, 0.40),
        (0.95, 0.00), (0.55, -0.24), (0.22, -0.45), (-0.18, -0.75),
        (-0.50, -1.35), (-0.80, -1.70), (-1.02, -1.55), (-0.75, -0.99),
        (-0.58, -0.50), (-0.35, 0.13), (-0.12, 0.78), (0.30, 1.38),
    ),
    "mushroom": _symmetric_profile((
        (0.00, 1.55), (0.85, 1.42), (1.50, 0.94), (1.78, 0.30),
        (1.66, 0.02), (0.75, -0.06), (0.56, -0.12), (0.55, -0.64),
        (0.69, -1.22), (0.46, -1.50), (0.00, -1.50),
    )),
    "cactus": (
        (0.00, 1.75), (0.38, 1.58), (0.48, 0.80), (0.57, 0.36),
        (0.95, 0.36), (1.00, 0.83), (1.28, 1.00), (1.55, 0.82),
        (1.54, 0.20), (1.30, -0.20), (0.60, -0.30), (0.52, -1.48),
        (0.25, -1.65), (0.00, -1.65), (-0.52, -1.48), (-0.56, -0.65),
        (-1.18, -0.62), (-1.51, -0.40), (-1.55, 0.30), (-1.30, 0.47),
        (-1.02, 0.33), (-1.00, -0.02), (-0.56, -0.02), (-0.48, 0.80),
        (-0.38, 1.58),
    ),
    "music-note": (
        (0.15, 1.70), (0.70, 1.48), (1.42, 1.20), (1.62, 0.87),
        (1.42, 0.70), (0.86, 1.00), (0.57, 1.04), (0.56, -0.60),
        (0.40, -1.10), (-0.15, -1.52), (-0.95, -1.52), (-1.40, -1.20),
        (-1.38, -0.75), (-0.91, -0.38), (-0.22, -0.30), (-0.14, 0.95),
        (-0.11, 1.55),
    ),
    "chess-knight": (
        (-0.35, 1.65), (0.35, 1.50), (1.02, 1.06), (1.30, 0.45),
        (1.20, -0.12), (0.92, -0.55), (0.75, -0.90), (1.30, -1.08),
        (1.45, -1.45), (1.18, -1.62), (-1.24, -1.62), (-1.44, -1.43),
        (-1.25, -1.04), (-0.75, -0.87), (-0.48, -0.42), (-0.26, 0.09),
        (-0.80, -0.08), (-1.28, -0.02), (-1.58, 0.33), (-1.45, 0.66),
        (-0.92, 1.05), (-0.80, 1.53), (-0.60, 1.62),
    ),
    "controller": _symmetric_profile((
        (0.00, 0.95), (0.50, 0.92), (1.00, 0.99), (1.38, 0.78),
        (1.65, 0.20), (1.85, -0.56), (1.68, -1.00), (1.35, -1.05),
        (0.90, -0.68), (0.58, -0.31), (0.00, -0.30),
    )),
    "paper-plane": (
        (-1.74, 0.73), (1.55, 1.45), (1.78, 1.22), (0.85, -1.52),
        (0.54, -1.65), (-0.13, -0.69), (-0.65, -1.08), (-0.78, -0.72),
        (-0.73, -0.30), (-1.70, 0.39),
    ),
    "camera": _symmetric_profile((
        (0.00, 1.35), (0.58, 1.35), (0.74, 0.98), (1.45, 0.98),
        (1.75, 0.75), (1.75, -0.83), (1.50, -1.10), (0.00, -1.15),
    )),
    "book": _symmetric_profile((
        (0.00, 0.92), (0.48, 1.25), (1.35, 1.38), (1.74, 1.18),
        (1.74, -1.00), (1.50, -1.20), (0.65, -1.02), (0.00, -1.45),
    )),
    "guitar": _symmetric_profile((
        (0.00, 1.85), (0.36, 1.78), (0.41, 1.48), (0.34, 1.20),
        (0.36, 0.65), (0.80, 0.42), (0.95, 0.12), (0.73, -0.27),
        (1.10, -0.58), (1.20, -1.04), (0.92, -1.48), (0.50, -1.67),
        (0.00, -1.70),
    )),
    "compass-arrow": _symmetric_profile((
        (0.00, 1.85), (0.24, 1.60), (1.26, -0.15), (1.34, -0.42),
        (1.05, -0.50), (0.52, -0.23), (0.45, -1.45), (0.00, -1.62),
    )),
    "hourglass": _symmetric_profile((
        (0.00, 1.65), (1.18, 1.60), (1.40, 1.40), (1.18, 0.95),
        (0.65, 0.46), (0.38, 0.00), (0.65, -0.46), (1.18, -0.95),
        (1.40, -1.40), (1.18, -1.60), (0.00, -1.65),
    )),
    "shield": _symmetric_profile((
        (0.00, 1.65), (0.68, 1.45), (1.48, 1.23), (1.60, 0.86),
        (1.52, 0.15), (1.20, -0.61), (0.63, -1.18), (0.00, -1.55),
    )),
    "crystal": (
        (-0.20, 1.80), (0.75, 1.43), (1.45, 0.53), (1.25, -0.68),
        (0.52, -1.55), (-0.43, -1.45), (-1.40, -0.59), (-1.45, 0.53),
        (-0.86, 1.48),
    ),
}


def motif_outline(motif: str) -> tuple[tuple[float, float], ...]:
    """Return one ordered, periodic outline with no repeated closing point."""
    if motif in _CURATED_OUTLINES:
        return _CURATED_OUTLINES[motif]

    if motif == "snowflake":
        # Angular crystal arms have broad tips and a connected hub. Unlike
        # a periodic spline, a polygon preserves those intended corners.
        return tuple((r*math.cos(math.radians(i*60+a)), r*math.sin(math.radians(i*60+a)))
                     for i in range(6) for a, r in ((-30, .95), (-10, 1.75), (10, 1.75)))

    points = []

    for i in range(64):
        t = 2.0 * math.pi * i / 64

        if motif == "heart":
            x = 1.8 * math.sin(t) ** 3
            y = 0.11 * (
                13 * math.cos(t)
                - 5 * math.cos(2 * t)
                - 2 * math.cos(3 * t)
                - math.cos(4 * t)
                + 1.5
            )
        elif motif == "flower":
            radius = 1.45 + 0.38 * math.cos(5 * t)
            x = radius * math.cos(t)
            y = radius * math.sin(t)
        elif motif == "sun":
            radius = 1.45 + 0.30 * math.cos(8 * t)
            x = radius * math.cos(t)
            y = radius * math.sin(t)
        elif motif == "star":
            # Five rounded tips; the second harmonic narrows the tips
            # relative to the softer, wider flower petals.
            radius = 1.37 + 0.42 * math.cos(5 * t) + 0.12 * math.cos(10 * t)
            x = radius * math.sin(t)
            y = radius * math.cos(t)
        elif motif == "bean":
            # One smooth kidney outline, without internal dimples or holes.
            x = 1.75 * math.cos(t)
            y = 1.05 * math.sin(t) + 0.66 * math.cos(2 * t) + 0.20
        elif motif == "shell":
            # A narrow rounded hinge and broad, shallow-scalloped fan.
            # No separate ribs or decorative islands.
            s = math.sin(t)
            x = (1.30 + 0.52 * s) * math.cos(t)
            y = 1.55 * s + 0.13 * max(0.0, s) ** 2 * math.cos(5 * x)
        elif motif == "reed":
            # A quiet bamboo-like stem with rounded ends and a gentle waist.
            s = math.sin(t)
            x = 0.76 * math.cos(t) * (1.0 + 0.9 * s ** 2)
            y = 1.85 * s
        elif motif == "leaf":
            c = math.cos(t)
            x = 1.10 * c * (0.35 + 0.65 * c ** 2)
            y = 1.82 * math.sin(t)
        elif motif == "droplet":
            s = math.sin(t)
            x = (1.20 - 0.45 * s) * math.cos(t)
            y = 1.75 * s
        elif motif == "diamond":
            c, s = math.cos(t), math.sin(t)
            x = 1.65 * c * (0.35 + 0.65 * abs(c))
            y = 1.65 * s * (0.35 + 0.65 * abs(s))
        elif motif == "fish":
            # A wide body, connected tail and no separate eye or scales.
            c = math.cos(t)
            waist = 0.50 * math.exp(-((c - 0.48) / 0.22) ** 2)
            tail = 0.90 * math.exp(-((c - 0.92) / 0.24) ** 2)
            x = 1.80 * c
            y = math.sin(t) * (1.03 - waist + tail)
        elif motif == "acorn":
            s = math.sin(t)
            shoulder = 0.24 * math.exp(-((s - 0.4) / 0.22) ** 2)
            x = (1.20 + 0.35 * s + shoulder) * math.cos(t)
            y = 1.68 * s
        elif motif == "cloud":
            s = math.sin(t)
            x = 1.78 * math.cos(t)
            y = 1.03 * s + 0.26 * max(0.0, s) * math.cos(4.7 * x)
        elif motif == "skateboard":
            # A smoothly upturned deck and two broad integrated wheel bulges.
            # Uniform samples avoid the spline overshoot of long straight spans.
            c, s = math.cos(t), math.sin(t)
            wheel = (math.exp(-((c - 0.55) / 0.18) ** 2)
                     + math.exp(-((c + 0.55) / 0.18) ** 2))
            x = 1.78 * c
            y = 0.36 * s + 0.18 * c ** 2 - 0.48 * max(0.0, -s) * wheel
        elif motif == "crescent":
            # Open concavity at the right, rather than an enclosed void.
            x = 1.15 * math.cos(t) - 0.80 * math.cos(2 * t) + 0.40
            y = 1.75 * math.sin(t)
        else:
            raise ValueError(f"Unknown motif: {motif}")

        points.append((x, y))

    return tuple(points)
