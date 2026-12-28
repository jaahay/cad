#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path

import trimesh


def validate(path: Path) -> tuple[bool, bool, tuple[float, float, float], int]:
    mesh = trimesh.load_mesh(path, process=True)
    if not isinstance(mesh, trimesh.Trimesh):
        raise ValueError(f"{path} did not load as a single mesh")

    components = len(mesh.split(only_watertight=False))
    return (
        bool(mesh.is_watertight),
        bool(mesh.is_winding_consistent),
        tuple(float(value) for value in mesh.extents),
        components,
    )


def validate_path(path: Path) -> int:
    paths = [path] if path.is_file() else sorted(path.rglob("*.stl"))
    if not paths:
        print(f"No STL files found at {path}")
        return 1

    failed = False
    for path in paths:
        watertight, winding, extents, components = validate(path)
        ok = watertight and winding and components == 1
        print(
            f"{path}: watertight={watertight} winding={winding} "
            f"components={components} extents={extents} ok={ok}"
        )
        failed |= not ok

    return 1 if failed else 0
