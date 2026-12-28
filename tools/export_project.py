#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from cadquery import exporters
import trimesh

from project_registry import parse_parameters, ProjectSpec, discover_projects, load_project_module


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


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


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Discover and export CAD project blueprints to STEP and STL."
    )
    parser.add_argument("project", nargs="?", help="Project slug under projects/")
    parser.add_argument("--blueprint", help="Build only one blueprint in the project")
    parser.add_argument("--all", action="store_true", help="Build every discovered project")
    parser.add_argument("--list", action="store_true", help="List discovered projects and blueprints")
    parser.add_argument("--param", action="append", default=[], metavar="NAME=VALUE")
    args = parser.parse_args()
    if args.param and (not args.blueprint or args.all or args.list):
        parser.error("--param requires a single --blueprint")

    projects = discover_projects()

    if args.list:
        if args.project or args.blueprint or args.all:
            parser.error("--list cannot be combined with build arguments")
        list_projects(projects)
        return 0

    if args.all:
        if args.project or args.blueprint:
            parser.error("--all cannot be combined with project or --blueprint")
        for spec in projects.values():
            export_project(spec)
        return 0

    if not args.project:
        parser.error("project is required unless --all or --list is used")
    if args.project not in projects:
        parser.error(
            f"unknown project {args.project!r}; choose from: {', '.join(projects)}"
        )

    try:
        export_project(projects[args.project], args.blueprint, parse_parameters(args.param))
    except ValueError as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
