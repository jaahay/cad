#!/usr/bin/env python3
"""Display canonical blueprint geometry without manufacturing exports."""
from __future__ import annotations

import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from .registry import ProjectSpec, load_project_module, repo_root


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
    from ocp_vscode import show, send_command
    from .viewer import deliver_scene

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
    settings = {}
    if getattr(module, "PREVIEW_FACES_ONLY", False):
        from ocp_vscode import Render
        settings = dict(modes=[Render.FACES] * len(parts), axes=False, axes0=False,
                        grid=False, metalness=0.0, roughness=0.65)
    deliver_scene(show, lambda: send_command("status", port=port),
                  tuple(parts.values()), names=list(parts), port=port, **settings)
    print(f"Previewed {spec.slug}/{blueprint}", flush=True)


def source_snapshot(spec: ProjectSpec) -> dict[Path, bytes]:
    """Track only canonical project source and its discovery contract."""
    paths = [
        spec.root / "cad.toml",
        *Path(__file__).parent.glob("*.py"),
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
            "-m", "cad_workspace", "preview", spec.slug,
            "--blueprint", blueprint, "--port", str(port),
        ]
        if parameters:
            from .cli import parameter_flags
            module = load_project_module(spec)
            flags = parameter_flags(module)
            for name, value in parameters.items():
                command.extend([flags[name], value])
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
