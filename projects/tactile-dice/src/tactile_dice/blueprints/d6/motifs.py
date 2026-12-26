"""Closed, continuous face-local count-mark outlines in millimeters."""

import math


# Each family declares its public id, outline id, label and two descriptions once.
# Raised/recessed style ids and labels derive from this ordered catalogue.
MOTIF_FAMILIES = (
    ("hearts", "heart", "Hearts",
     "Soft raised hearts.", "Heart-shaped impressions."),
    ("flowers", "flower", "Flowers",
     "Rounded five-petal flowers.", "Flower-shaped impressions."),
    ("stars", "star", "Stars",
     "Rounded five-point stars.", "Star-shaped impressions."),
    ("beans", "bean", "Beans",
     "Smooth rounded kidney shapes.", "Smooth bean-shaped impressions."),
    ("shells", "shell", "Shells",
     "Rounded scallop-shell silhouettes.", "Shell-shaped impressions."),
    ("reeds", "reed", "Reeds",
     "Smooth, gently waisted bamboo-like stems.", "Reed-shaped impressions."),
    ("leaves", "leaf", "Leaves",
     "Simple tapered leaf silhouettes.", "Leaf-shaped impressions."),
    ("droplets", "droplet", "Droplets",
     "Rounded teardrops.", "Droplet-shaped impressions."),
    ("diamonds", "diamond", "Diamonds",
     "Softened diamond silhouettes.", "Diamond-shaped impressions."),
    ("fish", "fish", "Fish",
     "Rounded fish silhouettes with broad tails.", "Fish-shaped impressions."),
    ("acorns", "acorn", "Acorns",
     "Smooth shoulders and tapered bases.", "Acorn-shaped impressions."),
    ("clouds", "cloud", "Clouds",
     "Soft, continuous cloud outlines.", "Cloud-shaped impressions."),
    ("crescents", "crescent", "Crescents",
     "Broad rounded crescent outlines.", "Crescent-shaped impressions."),
    ("bear-faces", "bear", "Teddy bears",
     "Rounded teddy-bear heads with integrated ears.", "Teddy-bear head impressions."),
    ("cat-faces", "cat", "Kittens",
     "Soft kitten heads with rounded pointed ears.", "Kitten head impressions."),
    ("bunny-faces", "bunny", "Bunnies",
     "Round bunny heads with broad long ears.", "Bunny head impressions."),
    ("puppy-faces", "puppy", "Puppies",
     "Rounded puppy heads with floppy ears.", "Puppy head impressions."),
    ("fox-faces", "fox", "Foxes",
     "Gentle fox heads with broad cheeks and tapered chins.", "Fox head impressions."),
    ("ducklings", "duckling", "Ducklings",
     "Rounded duckling silhouettes with a broad beak.", "Duckling impressions."),
    ("whales", "whale", "Whales",
     "Smooth whale silhouettes with connected tails.", "Whale impressions."),
    ("turtles", "turtle", "Turtles",
     "Rounded turtle silhouettes with broad flippers.", "Turtle impressions."),
    ("balloons", "balloon", "Balloons",
     "Smooth balloon silhouettes with a broad knot.", "Balloon impressions."),
    ("rockets", "rocket", "Rockets",
     "Rounded rocket silhouettes with integral fins.", "Rocket impressions."),
    ("comets", "comet", "Comets",
     "Rounded heads and broad sweeping tails.", "Impressed comets."),
    ("planets", "planet", "Ringed planets",
     "Solid planetary outlines with connected ring tips.", "Impressed ringed planets."),
    ("novas", "nova", "Novas",
     "Soft four-point celestial sparks.", "Impressed novas."),
    ("suns", "sun", "Suns",
     "Rounded sunbursts with broad rays.", "Impressed suns."),
    ("mountains", "mountain", "Mountains",
     "Two rounded peaks on a broad base.", "Impressed mountains."),
    ("waves", "wave", "Waves",
     "Single curling wave crests.", "Impressed waves."),
    ("flames", "flame", "Flames",
     "Rounded flames with a broad single tongue.", "Impressed flames."),
    ("lightning", "lightning", "Lightning",
     "Bold rounded zigzag silhouettes.", "Impressed lightning."),
    ("evergreens", "evergreen", "Evergreens",
     "Soft layered tree silhouettes with integrated trunks.", "Impressed evergreens."),
    ("feathers", "feather", "Feathers",
     "Smooth sweeping feather silhouettes without fine veins.", "Impressed feathers."),
    ("mushrooms", "mushroom", "Mushrooms",
     "Broad smooth caps and connected stems.", "Impressed mushrooms."),
    ("cacti", "cactus", "Cacti",
     "Rounded upright stems with broad side branches.", "Impressed cacti."),
    ("music-notes", "music-note", "Music notes",
     "Single broad-stemmed note silhouettes.", "Impressed music notes."),
    ("chess-knights", "chess-knight", "Chess knights",
     "Rounded horse-head chess-piece outlines.", "Impressed chess knights."),
    ("controllers", "controller", "Controllers",
     "Rounded gamepad outlines without button clusters.", "Impressed controllers."),
    ("paper-planes", "paper-plane", "Paper planes",
     "Softened folded-plane silhouettes.", "Impressed paper planes."),
    ("cameras", "camera", "Cameras",
     "Classic camera bodies with a raised silhouette at the top.", "Impressed cameras."),
    ("books", "book", "Books",
     "Open book silhouettes with broad pages.", "Impressed books."),
    ("guitars", "guitar", "Guitars",
     "Rounded instrument profiles with broad necks.", "Impressed guitars."),
    ("skateboards", "skateboard", "Skateboards",
     "Rounded deck profiles with connected wheels.", "Impressed skateboards."),
    ("compass-arrows", "compass-arrow", "Compass arrows",
     "Broad stylized compass pointers.", "Impressed compass arrows."),
    ("hourglasses", "hourglass", "Hourglasses",
     "Smooth waisted hourglass outlines.", "Impressed hourglasses."),
    ("shields", "shield", "Shields",
     "Rounded shield silhouettes with tapered bases.", "Impressed shields."),
    ("crystals", "crystal", "Crystals",
     "Soft faceted crystal silhouettes.", "Impressed crystals."),
)

MOTIF_STYLES = {
    style: (motif, recessed)
    for family, motif, _, _, _ in MOTIF_FAMILIES
    for style, recessed in ((family, False), (f"recessed-{family}", True))
}

MOTIF_OPTIONS = {
    style: (title, description)
    for family, _, label, raised_desc, recessed_desc in MOTIF_FAMILIES
    for style, title, description in (
        (family, label, raised_desc),
        (f"recessed-{family}", f"Recessed {label.lower()}", recessed_desc),
    )
}


def _symmetric_profile(half):
    """Mirror a right-hand contour from the top center to the bottom center."""
    return (*half, *((-x, y) for x, y in reversed(half[1:-1])))


# Curated silhouettes with continuous outlines, no interior holes or
# disconnected details, and broad connections between their features.
_CURATED_OUTLINES = {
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
