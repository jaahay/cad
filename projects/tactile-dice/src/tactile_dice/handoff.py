"""Neutral print handoffs."""

from __future__ import annotations

from dataclasses import dataclass
import json
import re
from pathlib import Path

from .blueprints.d6.design import DesignSpec
from .blueprints.d6.impressions import IMPRESSION_OPTIONS
from .manufacturing import showcase_manifest


HANDOFF_FORMAT = "tactile-dice-handoff/v4"


@dataclass(frozen=True)
class DesignRef:
    spec: DesignSpec
    shape_label: str
    number_label: str
    intensity_label: str
    name: str | None = None


    @property
    def impression_label(self):
        return IMPRESSION_OPTIONS[self.spec.impression][0]

    @property
    def part_name(self) -> str:
        if not self.name:
            return "die"
        title = self.name.replace("’", "").replace("'", "").lower()
        stem = re.sub("[^a-z0-9]+", "-", title).strip("-")
        if not stem:
            raise ValueError("A book title needs a usable filename")
        return f"{stem}-{self.spec.size}mm"

    @property
    def print_name(self) -> str:
        return f"{self.part_name}-print.stl" if self.name else "showcase.stl"

    @property
    def slug(self) -> str:
        return self.spec.slug

    def as_dict(self) -> dict[str, str]:
        return {
            **self.spec.as_dict(),
            **({"name": self.name} if self.name else {}),
            "shape_label": self.shape_label,
            "number_label": self.number_label,
            "intensity_label": self.intensity_label,
            "impression_label": self.impression_label,
        }


def handoff_record(design: DesignRef, screen: dict) -> dict:
    return {
        "format": HANDOFF_FORMAT,
        "design": design.as_dict(),
        "quality_screen": screen,
        "files": {
            "stl": f"stl/{design.part_name}.stl",
            "step": f"step/{design.part_name}.step",
            "print_stl": f"print/{design.print_name}",
        },
        "manufacturing": {
            "nominal_body_size_mm": int(design.spec.size),
            "handoff": "neutral",
            "recommended_print_file": f"print/{design.print_name}",
            "showcase": showcase_manifest(int(design.spec.size)),
            "post_processing": {
                "sanding": "none-by-default",
                "support_removal": (
                    "snap-or-cut breakaway rail; spot-deburr contacted edge only if needed"
                ),
                "painting": {
                    "optional": True,
                    "recommended_experiments": [
                        "unpainted",
                        "recessed-paint-fill",
                    ],
                },
            },
            "slicer_project_generated": False,
        },
    }


def write_handoff_manifest(output: Path, design: DesignRef, screen: dict) -> Path:
    output.mkdir(parents=True, exist_ok=True)
    payload = handoff_record(design, screen)
    path = output / "manifest.json"
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return path
