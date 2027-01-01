"""Canonical tactile-dice design parameters and face definitions."""

SIZE = 24.0
HALF = SIZE / 2.0
# Physical separation between independent details, before conversion to model units.
CLEARANCE = .40
POCKET_POSITION = 8.18
POCKET_RADIUS = .84
PIP_OFFSET = 4.7
# Keep the projected pip opening constant across intensity levels.
PIP_OPENING_DIAMETER = 3.75

# Nested-steps body treatment.
NESTED_OUTER_PANEL = 17.5
NESTED_INNER_PANEL = 13.5
NESTED_OUTER_DEPTH = 0.25
NESTED_INNER_DEPTH = 0.45

# Standard d6 layout chosen for this family:
# +Z=1, -Z=6, +Y=2, -Y=5, +X=3, -X=4.
# Opposite faces sum to 7.
FACE_VALUES = {
    "+Z": 1,
    "-Z": 6,
    "+Y": 2,
    "-Y": 5,
    "+X": 3,
    "-X": 4,
}

PIPS = {
    1: [(0, 0)],
    2: [(-1, 1), (1, -1)],
    3: [(-1, 1), (0, 0), (1, -1)],
    4: [(-1, 1), (1, 1), (-1, -1), (1, -1)],
    5: [(-1, 1), (1, 1), (0, 0), (-1, -1), (1, -1)],
    6: [(-1, 1), (-1, 0), (-1, -1), (1, 1), (1, 0), (1, -1)],
}

OPPOSITE_FACES = (("+Z", "-Z"), ("+Y", "-Y"), ("+X", "-X"))
