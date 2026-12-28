#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from cadquery import exporters
import trimesh

from .registry import ProjectSpec, load_project_module, repo_root


def normalize_stl(path: Path) -> None:
    """Normalize exporter topology without changing the intended CAD surface."""
    mesh = trimesh.load_mesh(path, process=False)
    if not isinstance(mesh, trimesh.Trimesh):
        raise ValueError(f"{path} did not load as a single mesh")
    mesh.merge_vertices()
    mesh.update_faces(mesh.nondegenerate_faces())
    mesh.remove_unreferenced_vertices()
    mesh.update_faces(mesh.unique_faces())
    mesh.remove_unreferenced_vertices()
    mesh.export(path)


def export_parts(parts: dict[str, object], output: Path) -> Path:
    """Export a non-empty part mapping to STEP and normalized STL files."""
    if not isinstance(parts, dict) or not parts:
        raise TypeError("parts must be a non-empty mapping")

    step_dir = output / "step"
    stl_dir = output / "stl"
    step_dir.mkdir(parents=True, exist_ok=True)
    stl_dir.mkdir(parents=True, exist_ok=True)

    for part_name, model in parts.items():
        if not isinstance(part_name, str) or not part_name:
            raise TypeError(f"invalid part name {part_name!r}")

        exporters.export(model, str(step_dir / f"{part_name}.step"))
        stl_path = stl_dir / f"{part_name}.stl"
        exporters.export(
            model,
            str(stl_path),
            tolerance=0.03,
            angularTolerance=0.08,
        )
        normalize_stl(stl_path)

    return output


def export_design(module, slug: str, blueprint: str, parameters: dict[str, str]) -> Path:
    resolved = module.resolve_design(blueprint, parameters)
    parts = module.build(blueprint, **resolved)
    report = getattr(module, "quality_report", None)
    quality = report(blueprint, resolved, parts) if report is not None else None
    output = repo_root() / "build" / slug / blueprint
    if resolved:
        canonical = json.dumps(resolved, sort_keys=True, separators=(",", ":"))
        output /= hashlib.sha256(canonical.encode()).hexdigest()
    export_parts(parts, output)
    metadata = {"project": slug, "blueprint": blueprint, "parameters": resolved}
    (output / "design.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    if quality is not None:
        (output / "quality.json").write_text(json.dumps(quality, indent=2) + "\n", encoding="utf-8")
    return output


def export_blueprint(spec: ProjectSpec, blueprint: str, parameters: dict[str, str]) -> Path:
    module = load_project_module(spec)
    module.validate_project()

    available = tuple(module.blueprints())
    if blueprint not in available:
        raise SystemExit(
            f"Unknown blueprint {blueprint!r} for {spec.slug}; "
            f"choose from: {', '.join(available)}"
        )

    output = export_design(module, spec.slug, blueprint, parameters)
    print(f"Exported {output.relative_to(repo_root())}")
    return output


def export_project(spec: ProjectSpec, blueprint: str | None = None, parameters: dict[str, str] | None = None) -> None:
    module = load_project_module(spec)
    module.validate_project()
    available = tuple(module.blueprints())
    if not available:
        raise ValueError(f"{spec.slug}: project exposes no blueprints")

    selected = (blueprint,) if blueprint is not None else available
    for name in selected:
        export_blueprint(spec, name, parameters or {})


def list_projects(projects: dict[str, ProjectSpec]) -> None:
    for slug, spec in projects.items():
        module = load_project_module(spec)
        module.validate_project()
        print(f"{slug} [{spec.backend}]")
        for blueprint in module.blueprints():
            print(f"  {blueprint}")
