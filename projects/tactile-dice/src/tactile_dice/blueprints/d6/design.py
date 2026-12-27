"""Coherent Tactile Dice design specification and tactile-intensity presets."""

from __future__ import annotations

from dataclasses import dataclass


INTENSITY_DEPTHS = {
    "gentle": 0.65,
    "standard": 0.90,
    "bold": 1.15,
}


@dataclass(frozen=True)
class DesignSpec:
    """A body composition or preset, number style, and tactile intensity."""

    body: str
    number_style: str
    intensity: str = "standard"

    @property
    def slug(self) -> str:
        return f"{self.body}--{self.number_style}--{self.intensity}"

    def as_dict(self) -> dict[str, str]:
        return {
            "body": self.body,
            "number_style": self.number_style,
            "intensity": self.intensity,
        }


def validate_intensity(intensity: str) -> None:
    if intensity not in INTENSITY_DEPTHS:
        raise ValueError(
            f"Unknown tactile intensity {intensity!r}; "
            f"choose from: {', '.join(INTENSITY_DEPTHS)}"
        )


def intensity_depth(intensity: str) -> float:
    validate_intensity(intensity)
    return INTENSITY_DEPTHS[intensity]
