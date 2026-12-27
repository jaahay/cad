"""Physical d6 profiles in mm, including the original Mochi comparison."""

from dataclasses import dataclass
from math import sqrt

from .parameters import SIZE

DEFAULT_SIZE = "16"


@dataclass(frozen=True)
class SizeProfile:
    mm: int
    mochi_fillet: float
    pitch: float
    opening: float
    standard_depth: float

    @property
    def scale(self):
        return self.mm / SIZE


PROFILES = {
    "24": SizeProfile(24, 3.8, 4.7, 3.75, 0.9),
    "20": SizeProfile(20, 3.2, 4.0, 3.2, 0.8),
    "16": SizeProfile(16, 2.5, 3.3, 2 * sqrt(2 * 1.6 * 0.65 - 0.65**2), 0.65),
}
