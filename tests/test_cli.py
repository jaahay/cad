"""Application-level contract tests; geometry builds are exercised elsewhere."""
from unittest.mock import Mock

import pytest

from cad_workspace import cli, export, preview
from cad_workspace.registry import discover_projects
from tactile_dice import application, project


def test_project_list(capsys):
    assert cli.main(["list"]) == 0
    output = capsys.readouterr().out
    assert "tactile-dice" in output and "d6" in output
    assert "weekly-pill-organizer" in output and "rotary-vault" in output


def test_export_all_defaults(monkeypatch):
    operation = Mock()
    monkeypatch.setattr(export, "export_project", operation)
    assert cli.main(["export", "--all"]) == 0
    assert [call.args[0].slug for call in operation.call_args_list] == list(discover_projects())


def test_fixed_project_export_and_preview(monkeypatch):
    raw = Mock()
    watch = Mock()
    monkeypatch.setattr(export, "export_blueprint", raw)
    monkeypatch.setattr(preview, "watch", watch)
    assert cli.main(["export", "weekly-pill-organizer"]) == 0
    assert raw.call_args.args[0].slug == "weekly-pill-organizer"
    assert raw.call_args.args[1:] == ("rotary-vault", {})
    for argv in (
        ["preview", "weekly-pill-organizer", "--watch", "--port", "4444"],
        ["preview", "--watch", "--port", "4444", "weekly-pill-organizer"],
    ):
        assert cli.main(argv) == 0
        assert watch.call_args.args[0].slug == "weekly-pill-organizer"
        assert watch.call_args.args[1:] == ("rotary-vault", 4444, {})


def test_same_parameter_flags_for_preview_and_export(monkeypatch):
    watcher = Mock()
    exporter = Mock()
    monkeypatch.setattr(preview, "watch", watcher)
    monkeypatch.setattr(application, "export", exporter)
    parameters = ["--size", "20", "--numbers", "paws", "--base", "balanced"]
    assert cli.main(["preview", "tactile-dice", "--watch", *parameters]) == 0
    assert cli.main(["export", "tactile-dice", *parameters]) == 0
    expected = {"size": "20", "number_style": "paws", "base": "balanced"}
    assert watcher.call_args.args[3] == expected
    assert exporter.call_args.args == (project, "d6", expected)


@pytest.mark.parametrize("argv", [
    ["export", "weekly-pill-organizer", "--size", "20"],
    ["export", "weekly-pill-organizer", "--handoff"],
    ["batch", "weekly-pill-organizer", "--vary", "size"],
    ["design", "weekly-pill-organizer"],
    ["export", "--all", "tactile-dice"],
    ["preview", "tactile-dice", "--param", "size=20"],
])
def test_unsupported_workflows_and_obsolete_flags_rejected(argv):
    with pytest.raises(SystemExit) as caught:
        cli.main(argv)
    assert caught.value.code == 2


def test_incompatible_traits_fail_before_preview(monkeypatch):
    watcher = Mock()
    monkeypatch.setattr(preview, "watch", watcher)
    assert cli.main(["preview", "tactile-dice", "--watch",
                     "--body", "mochi-soft", "--base", "balanced"]) == 2
    watcher.assert_not_called()


def test_fixed_project_interactive_selection(monkeypatch):
    operation = Mock()
    monkeypatch.setattr(export, "export_blueprint", operation)
    choices = iter(["2", "1"])
    monkeypatch.setattr("builtins.input", lambda _: next(choices))
    assert cli.main([]) == 0
    assert operation.call_args.args[0].slug == "weekly-pill-organizer"
    assert operation.call_args.args[1:] == ("rotary-vault", {})


def test_unrelated_project_is_never_imported(monkeypatch, tmp_path):
    original = cli.load_project_module

    def load(spec):
        assert spec.slug != "tactile-dice"
        return original(spec)

    monkeypatch.setattr(cli, "load_project_module", load)
    monkeypatch.setattr(export, "export_blueprint", Mock())
    with pytest.raises(SystemExit) as result:
        cli.main(["--help"])
    assert result.value.code == 0
    assert cli.main(["validate", str(tmp_path)]) == 1
    assert cli.main(["export", "weekly-pill-organizer"]) == 0


def test_back_then_roll_summary(monkeypatch, capsys):
    answers = iter(["2", "b", "1", "4", "1 1 1 1 1 1 0 1"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    assert cli.main([]) == 0
    assert "Readable rolls: 6 of 7" in capsys.readouterr().out


def test_failed_history_startup_returns_failure(monkeypatch, tmp_path):
    from pathlib import Path
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    history = tmp_path / ".tactile-dice" / "history.json"
    history.parent.mkdir()
    history.write_text("{")
    assert cli.main(["design", "tactile-dice"]) == 1
    assert history.read_text() == "{"


def test_documented_commands_resolve_without_building_geometry(monkeypatch):
    import re
    import shlex

    root = cli.repo_root()
    guides = [root / "README.md", *root.glob("projects/*/README.md")]
    examples = {
        match.group(1).strip()
        for guide in guides
        for match in re.finditer(r"(?:^|`)uv run cad\b([^`\n]*)", guide.read_text(encoding="utf-8"), re.M)
    }
    assert any("--vary texture" in example for example in examples)
    # Keep real parsing, design resolution and batch planning. Stop at I/O.
    for owner, functions in (
        (cli, ("interactive",)),
        (cli.mesh, ("validate_path",)),
        (preview, ("preview", "watch")),
        (export, ("export_blueprint", "export_project")),
        (application, ("create_handoff", "export_design", "create_prototype_batch", "run_explorer")),
    ):
        for name in functions:
            monkeypatch.setattr(owner, name, Mock(return_value=0))
    for example in sorted(examples):
        argv = shlex.split(example)
        if "--help" in argv:
            with pytest.raises(SystemExit) as result:
                cli.main(argv)
            assert result.value.code == 0
        else:
            assert cli.main(argv) == 0, example
