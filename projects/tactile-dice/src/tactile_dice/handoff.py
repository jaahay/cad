"""Neutral print handoffs and one-trait prototype-batch metadata."""

from __future__ import annotations

from dataclasses import dataclass
import json
import re
from pathlib import Path
import shutil

from .blueprints.d6.design import DesignSpec
from .blueprints.d6.variations import TRAITS, TRAIT_LABELS
from .manufacturing import showcase_manifest


HANDOFF_FORMAT = "tactile-dice-handoff/v4"
BATCH_FORMAT = "tactile-dice-prototype-batch/v4"


@dataclass(frozen=True)
class DesignRef:
    spec: DesignSpec
    shape_label: str
    number_label: str
    intensity_label: str
    name: str | None = None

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
        }


@dataclass(frozen=True)
class BatchCandidate:
    label: str
    design: DesignRef
    handoff_dir: str
    plate_stl: str
    quality_notes: tuple[str, ...]

    def as_dict(self) -> dict[str, object]:
        return {
            "label": self.label,
            "design": self.design.as_dict(),
            "handoff_dir": self.handoff_dir,
            "plate_stl": self.plate_stl,
            "quality_notes": list(self.quality_notes),
        }


def candidate_label(index: int) -> str:
    """Return A..Z, AA..AZ, ... labels for zero-based candidate indices."""
    if index < 0:
        raise ValueError("candidate index must be non-negative")

    value = index + 1
    label = ""
    while value:
        value, remainder = divmod(value - 1, 26)
        label = chr(ord("A") + remainder) + label
    return label


def write_handoff_manifest(output: Path, design: DesignRef, screen: dict) -> Path:
    output.mkdir(parents=True, exist_ok=True)
    payload = {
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

    path = output / "manifest.json"
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return path


def copy_plate_stl(
    source: Path,
    plate_dir: Path,
    label: str,
) -> Path:
    if not source.is_file():
        raise FileNotFoundError(source)

    plate_dir.mkdir(parents=True, exist_ok=True)
    target = plate_dir / f"{label}.stl"
    shutil.copy2(source, target)
    return target


def write_batch_summary(
    output: Path,
    baseline: DesignRef,
    requested_trait: str,
    varied_trait: str,
    candidates: tuple[BatchCandidate, ...],
) -> tuple[Path, Path]:
    if requested_trait not in (*TRAITS, "surprise"):
        raise ValueError(f"unknown requested trait: {requested_trait}")
    if varied_trait not in TRAITS:
        raise ValueError(f"unknown varied trait: {varied_trait}")
    if requested_trait != "surprise" and requested_trait != varied_trait:
        raise ValueError("non-surprise batch must vary the requested trait")
    if not candidates:
        raise ValueError("prototype batch must contain at least one candidate")
    if candidates[0].design != baseline:
        raise ValueError("prototype batch must keep the baseline as candidate A")

    output.mkdir(parents=True, exist_ok=True)
    payload = {
        "format": BATCH_FORMAT,
        "baseline": baseline.as_dict(),
        "requested_trait": requested_trait,
        "varied_trait": varied_trait,
        "candidates": [candidate.as_dict() for candidate in candidates],
    }

    manifest_path = output / "batch.json"
    manifest_path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    lines = [
        "# Tactile Dice Prototype Batch",
        "",
        (
            "Starting die: "
            f"**{baseline.shape_label} + {baseline.number_label} + "
            f"{baseline.intensity_label} · {baseline.spec.size} mm**"
        ),
        f"What changes: **{TRAIT_LABELS[varied_trait]}**",
    ]
    if requested_trait == "surprise":
        lines.append("Requested mode: **Surprise me**")

    lines.extend(
        [
            "",
            "Select all STL files in `plate/` and open or drag them into your slicer together.",
            "This is a neutral handoff; no slicer project file is generated.",
            "",
            "| Label | Shape | Numbers | Number depth | Size | Plate STL |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
    )
    for candidate in candidates:
        lines.append(
            "| "
            f"{candidate.label} | "
            f"{candidate.design.shape_label} | "
            f"{candidate.design.number_label} | "
            f"{candidate.design.intensity_label} | {candidate.design.spec.size} mm | "
            f"`{candidate.plate_stl}` |"
        )

    lines.extend(["", "CAD checks (test printed dice to confirm):"])
    for candidate in candidates:
        for note in candidate.quality_notes:
            lines.append(f"- {candidate.label}: {note}")
    if not any(candidate.quality_notes for candidate in candidates):
        lines.append("- No concerns found in the sampled CAD checks.")

    readme_path = output / "README.md"
    readme_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return manifest_path, readme_path
