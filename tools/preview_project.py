#!/usr/bin/env python3
"""Display canonical blueprint geometry without manufacturing exports."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from project_registry import parse_parameters, ProjectSpec, discover_projects, load_project_module, repo_root


def available_blueprints(spec: ProjectSpec) -> tuple[str, ...]:
    module = load_project_module(spec)
    module.validate_project()
    return tuple(module.blueprints())


def choose_blueprint(projects: dict[str, ProjectSpec]) -> tuple[str, str]:
    choices = [
        (slug, blueprint)
        for slug, spec in projects.items()
        for blueprint in available_blueprints(spec)
    ]
    if not choices:
        raise ValueError("No blueprints available")
    for index, (slug, blueprint) in enumerate(choices, 1):
        print(f"  {index}) {slug}/{blueprint}")
    while True:
        try:
            index = int(input("Blueprint number: "))
        except ValueError:
            print("Choose a number from the list.")
            continue
        if 1 <= index <= len(choices):
            return choices[index - 1]
        print("Choose a number from the list.")


def preview(spec: ProjectSpec, blueprint: str, port: int, parameters: dict[str, str] | None = None) -> None:
    from ocp_vscode import show

    module = load_project_module(spec)
    module.validate_project()
    available = tuple(module.blueprints())
    if blueprint not in available:
        raise ValueError(
            f"Unknown blueprint {blueprint!r} for {spec.slug}; "
            f"choose from: {', '.join(available)}"
        )
    resolved = module.resolve_design(blueprint, parameters or {})
    parts = module.build(blueprint, **resolved)
    if not isinstance(parts, dict) or not parts:
        raise TypeError("parts must be a non-empty mapping")
    if any(not isinstance(name, str) or not name for name in parts):
        raise TypeError("part names must be non-empty strings")
    show(*parts.values(), names=list(parts), port=port)
    print(f"Previewed {spec.slug}/{blueprint}", flush=True)


def source_snapshot(spec: ProjectSpec) -> dict[Path, bytes]:
    """Track only canonical project source and its discovery contract."""
    paths = [
        spec.root / "cad.toml",
        repo_root() / "tools" / "project_registry.py",
        *spec.source_dir.rglob("*.py"),
    ]
    snapshot = {}
    for path in paths:
        try:
            snapshot[path] = hashlib.sha256(path.read_bytes()).digest()
        except FileNotFoundError:
            # An editor may replace a file atomically while we scan.
            continue
    return snapshot


def rebuild(spec: ProjectSpec, blueprint: str, port: int, parameters: dict[str, str] | None = None) -> bool:
    # A fresh interpreter avoids stale imported modules. An isolated bytecode
    # cache also avoids stale timestamp-based .pyc files on rapid edits.
    with tempfile.TemporaryDirectory(prefix="cad-preview-") as cache:
        command = [
            sys.executable, "-B", "-X", f"pycache_prefix={cache}",
            str(Path(__file__).resolve()), spec.slug,
            "--blueprint", blueprint, "--port", str(port),
        ]
        for name, value in (parameters or {}).items():
            command.extend(["--param", f"{name}={value}"])
        result = subprocess.run(command, cwd=repo_root(), check=False)
    if result.returncode:
        print("Preview failed; fix the source or viewer, then save to retry.", flush=True)
    return result.returncode == 0


def watch(spec: ProjectSpec, blueprint: str, port: int, parameters: dict[str, str] | None = None) -> None:
    print(f"Watching {spec.slug}/{blueprint}. Ctrl+C to stop.", flush=True)
    built = source_snapshot(spec)
    rebuild(spec, blueprint, port, parameters)
    while True:
        time.sleep(0.25)
        candidate = source_snapshot(spec)
        if candidate == built:
            continue
        # Wait for a stable snapshot, coalescing edits across multiple files.
        time.sleep(0.3)
        if source_snapshot(spec) != candidate:
            continue
        built = candidate
        # Serial builds; any edits during a build are observed on the next poll.
        rebuild(spec, blueprint, port, parameters)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", nargs="?")
    parser.add_argument("--blueprint")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--port", type=int, default=3939)
    parser.add_argument("--param", action="append", default=[], metavar="NAME=VALUE")
    args = parser.parse_args()
    if args.param and not args.blueprint:
        parser.error("--param requires --blueprint")
    if args.list and (args.project or args.blueprint or args.watch):
        parser.error("--list cannot be combined with preview arguments")
    if args.blueprint and not args.project:
        parser.error("--blueprint requires a project")
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")

    try:
        projects = discover_projects()
        if args.list:
            for slug, spec in projects.items():
                for blueprint in available_blueprints(spec):
                    print(f"{slug}/{blueprint}")
            return 0
        if args.project and args.project not in projects:
            parser.error(f"Unknown project {args.project!r}; choose from: {', '.join(projects)}")

        if args.blueprint:
            slug, blueprint = args.project, args.blueprint
        else:
            selection = {args.project: projects[args.project]} if args.project else projects
            slug, blueprint = choose_blueprint(selection)
        spec = projects[slug]
        parameters = parse_parameters(args.param)
        if args.watch:
            if parameters:
                load_project_module(spec).resolve_design(blueprint, parameters)
            watch(spec, blueprint, args.port, parameters)
        else:
            preview(spec, blueprint, args.port, parameters)
        return 0
    except KeyboardInterrupt:
        print("\nPreview stopped.")
        return 130
    except EOFError:
        parser.error("Select a blueprint interactively or pass project and --blueprint")
    except (ValueError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
