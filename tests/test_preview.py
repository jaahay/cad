from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from cad_workspace import preview
from cad_workspace.registry import ProjectSpec, discover_projects


class PreviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.spec = ProjectSpec(
            "example", "Example", "cadquery", "example.project",
            self.root, self.root / "src",
        )
        self.spec.source_dir.mkdir()

    def test_preview_uses_named_parts_without_export(self):
        parts = {"body": object(), "lid": object()}
        module = SimpleNamespace(
            validate_project=Mock(), blueprints=lambda: ("sample",),
            resolve_design=lambda name, params: params,
            build=Mock(return_value=parts),
        )
        show = Mock()
        with patch.dict(sys.modules, {"ocp_vscode": SimpleNamespace(show=show, send_command=lambda *a, **kw: {"model_seq": show.call_count})}):
            with patch.object(preview, "load_project_module", return_value=module):
                preview.preview(self.spec, "sample", 3939)
                with self.assertRaisesRegex(ValueError, "Unknown blueprint"):
                    preview.preview(self.spec, "missing", 3939)
        module.build.assert_called_once_with("sample")
        show.assert_called_once_with(*parts.values(), names=list(parts), port=3939)
        self.assertFalse((self.root / "build").exists())

    def test_failed_geometry_does_not_replace_view(self):
        module = SimpleNamespace(
            validate_project=Mock(), blueprints=lambda: ("sample",),
            resolve_design=lambda name, params: params,
            build=Mock(side_effect=RuntimeError("bad geometry")),
        )
        show = Mock()
        with patch.dict(sys.modules, {"ocp_vscode": SimpleNamespace(show=show, send_command=lambda *a, **kw: {"model_seq": show.call_count})}):
            with patch.object(preview, "load_project_module", return_value=module):
                with self.assertRaisesRegex(RuntimeError, "bad geometry"):
                    preview.preview(self.spec, "sample", 3939)
        show.assert_not_called()

    def test_snapshot_tracks_source_add_edit_delete_and_manifest(self):
        initial = preview.source_snapshot(self.spec)
        source = self.spec.source_dir / "body.py"
        source.write_text("x=1", encoding="utf-8")
        added = preview.source_snapshot(self.spec)
        self.assertNotEqual(initial, added)
        source.write_text("x=2", encoding="utf-8")
        edited = preview.source_snapshot(self.spec)
        self.assertNotEqual(added, edited)
        (self.spec.root / "cad.toml").write_text("slug='example'", encoding="utf-8")
        manifest = preview.source_snapshot(self.spec)
        self.assertNotEqual(edited, manifest)
        source.unlink()
        self.assertNotIn(source, preview.source_snapshot(self.spec))
        (self.spec.root / "build").mkdir()
        before = preview.source_snapshot(self.spec)
        (self.spec.root / "build" / "generated.py").write_text("ignored")
        self.assertEqual(before, preview.source_snapshot(self.spec))

    def test_rebuild_uses_fresh_process_and_returns_failure(self):
        with patch.object(preview.subprocess, "run", return_value=subprocess.CompletedProcess([], 1)) as run:
            self.assertFalse(preview.rebuild(self.spec, "sample", 4444))
        command = run.call_args.args[0]
        self.assertEqual(command[0], sys.executable)
        self.assertIn("-B", command)
        self.assertTrue(any(arg.startswith("pycache_prefix=") for arg in command))
        self.assertEqual(command[-5:], ["example", "--blueprint", "sample", "--port", "4444"])
        self.assertFalse(run.call_args.kwargs["check"])

    def test_watch_coalesces_changes_and_recovers_after_failure(self):
        # Initial build, stable change, unstable change, settled change, then stop.
        with patch.object(preview, "source_snapshot", side_effect=[
            {}, {}, {"a": b"1"}, {"a": b"1"},
            {"a": b"2"}, {"a": b"3"}, {"a": b"3"}, {"a": b"3"},
            KeyboardInterrupt,
        ]), patch.object(preview.time, "sleep"), patch.object(
            preview, "rebuild", side_effect=[True, False, True]
        ) as rebuild:
            with self.assertRaises(KeyboardInterrupt):
                preview.watch(self.spec, "sample", 3939)
        self.assertEqual(rebuild.call_count, 3)

    def test_menu_uses_registry_order(self):
        with patch.object(preview, "available_blueprints", return_value=("a", "b")):
            with patch("builtins.input", side_effect=["oops", "0", "2"]):
                self.assertEqual(preview.choose_blueprint({"example": self.spec}), ("example", "b"))

    def test_vscode_tasks_do_not_use_shell(self):
        path = preview.repo_root() / ".vscode" / "tasks.json"
        tasks = json.loads(path.read_text(encoding="utf-8"))["tasks"]
        by_label = {task["label"]: task for task in tasks}
        self.assertEqual(set(by_label), {
            "CAD: Start Viewer Backend", "CAD: Preview Blueprint Changes",
            "CAD: Open Designer",
        })
        explorer = by_label["CAD: Open Designer"]
        self.assertEqual(explorer["args"], ["run", "cad"])
        for task in tasks:
            self.assertEqual(task["type"], "process")
            self.assertEqual(task["command"], "uv")
            self.assertEqual(task["options"]["cwd"], "${workspaceFolder}")
        self.assertEqual(by_label["CAD: Start Viewer Backend"]["args"], [
            "run", "python", "-m", "ocp_vscode", "--backend", "--port", "3939"
        ])
        self.assertEqual(by_label["CAD: Preview Blueprint Changes"]["args"], [
            "run", "cad", "preview", "--watch"
        ])


if __name__ == "__main__":
    unittest.main()


def test_preview_and_export_share_resolved_design(tmp_path):
    import cadquery as cq
    from cad_workspace import export as export_project
    from tactile_dice import project

    spec = discover_projects()["tactile-dice"]
    cube = cq.Workplane("XY").box(16, 16, 16).val()
    viewer = SimpleNamespace(show=Mock(), Render=SimpleNamespace(FACES="faces"),
                             send_command=Mock(side_effect=[{"model_seq": 0}, {"model_seq": 1}]))
    with patch.dict(sys.modules, {"ocp_vscode": viewer}), \
         patch.object(project, "build", return_value={"die": cube}) as build, \
         patch.object(export_project, "repo_root", return_value=tmp_path), \
         patch.object(export_project, "export_parts", side_effect=lambda parts, path: path.mkdir(parents=True, exist_ok=True)):
        preview.preview(spec, "d6", 3939, {"body": "facet"})
        assert viewer.show.call_args.kwargs["modes"] == ["faces"]
        output = export_project.export_blueprint(spec, "d6", {"base": "faceted"})
        assert build.call_args_list[0] == build.call_args_list[1]
        metadata = json.loads((output / "design.json").read_text())
        assert metadata["parameters"] == build.call_args.kwargs
        assert json.loads((output / "quality.json").read_text())["nominal_size_mm"] == 16
        assert output == export_project.export_blueprint(spec, "d6", {"body": "facet"})
        assert output != export_project.export_blueprint(spec, "d6", {"body": "facet", "number_style": "paws"})


def test_watch_rebuild_passes_public_project_flags():
    spec = discover_projects()["tactile-dice"]
    with patch.object(preview.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run:
        assert preview.rebuild(spec, "d6", 3939, {"number_style": "paws", "size": "20"})
    command = run.call_args.args[0]
    assert ["-m", "cad_workspace", "preview", "tactile-dice"] == command[4:8]
    assert command[-4:] == ["--numbers", "paws", "--size", "20"]
