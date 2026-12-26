"""Exercise exploration without launching a viewer or rebuilding the catalog."""
import random
from pathlib import Path
import sys
from unittest.mock import Mock

import pytest

from tactile_dice import project
from tactile_dice.blueprints.d6 import variations
from tactile_dice.blueprints.d6.design import DesignSpec

sys.path.append(str(Path(__file__).resolve().parents[1]))
from dice_explorer import describe, explore, load_favorite


def session(monkeypatch, favorite, actions, show):
    steps = iter(actions)
    handoff = Mock()
    build = Mock(side_effect=lambda spec: {"die": Mock()})
    monkeypatch.setattr(project, "build_design_spec", build)

    def choose(title, options, **kwargs):
        choice = next(steps)
        if choice is not None:
            assert choice in [row[0] for row in options]
        return choice

    explore(project, choose, handoff, back="back", show=show, favorite=favorite)
    assert list(steps) == []
    return build, handoff


def test_compare_edit_undo_favorite_and_export(monkeypatch, tmp_path):
    favorite = tmp_path / "favorite.json"
    show = Mock()
    build, handoff = session(monkeypatch, favorite, [
        "compare", "preset", "corner-pocket", "numbers", "0", "keep", "save",
        "undo", "restore", "load", "export", "compare", None,
    ], show)
    saved = load_favorite(project, favorite)
    assert saved.body == project.make_custom_body_slug("balanced", corner="pockets")
    assert saved.number_style == "bubbles"
    assert build.call_count == 3
    assert len(show.call_args_list[1].args) == 2
    assert len(show.call_args.args) == 1
    handoff.assert_called_once_with(project, saved.body, "bubbles", "standard")


def test_failed_preview_and_broken_favorite_keep_current(monkeypatch, tmp_path):
    favorite = tmp_path / "favorite.json"
    favorite.write_text("{}", encoding="utf-8")
    show = Mock(side_effect=[None, RuntimeError("offline"), None, None])
    _, handoff = session(monkeypatch, favorite, [
        "numbers", "0", "load", "export", None,
    ], show)
    handoff.assert_called_once_with(project, project.make_custom_body_slug("mochi"),
                                    "pips", "standard")


@pytest.mark.parametrize("body", project.public_custom_body_specs())
def test_surprise_changes_one_compatible_trait(body):
    initial = DesignSpec(body.slug, "paws")
    new = variations.surprise(initial, random.Random(17))
    assert project.resolve_design("d6", new.as_dict()) == new.as_dict()
    before, after = describe(project, initial), describe(project, new)
    assert sum(before[k] != after[k] for k in before) == 1


def test_try_many_keep_one_then_undo_and_redo(monkeypatch, tmp_path):
    show = Mock()
    build, handoff = session(monkeypatch, tmp_path / "favorite.json", [
        "numbers", "0", "1", "keep", "undo", "redo", "export", None,
    ], show)
    assert build.call_count == 3
    assert [len(call.args) for call in show.call_args_list] == [1, 2, 2, 1, 1, 1]
    handoff.assert_called_once_with(project, project.make_custom_body_slug("mochi"),
                                    "buttons", "standard")


def test_cancel_restores_pin_and_preserves_redo(monkeypatch, tmp_path):
    show = Mock()
    _, handoff = session(monkeypatch, tmp_path / "favorite.json", [
        "compare", "numbers", "0", "keep", "undo",
        "numbers", "1", "back", "export", "redo", "export", None,
    ], show)
    assert [call.args[2] for call in handoff.call_args_list] == ["pips", "bubbles"]
    assert len(show.call_args.args) == 2


@pytest.mark.parametrize("decision, expected", [
    ("cancel", "pips"), ("back", "pips"), ("replace", "bubbles"),
])
def test_replace_favorite_is_deliberate(monkeypatch, tmp_path, decision, expected):
    favorite = tmp_path / "favorite.json"
    session(monkeypatch, favorite, [
        "save", "numbers", "0", "keep", "save", decision, None,
    ], Mock())
    assert load_favorite(project, favorite).number_style == expected


def test_quitting_trial_restores_original_view(monkeypatch, tmp_path):
    show = Mock()
    session(monkeypatch, tmp_path / "favorite.json", ["numbers", "0", None], show)
    assert show.call_args_list[0] == show.call_args_list[-1]
    assert len(show.call_args_list[1].args) == 2


def test_new_edit_after_undo_drops_redo(monkeypatch, tmp_path):
    actions = iter(["numbers", "0", "keep", "undo", "preset", "facet", None])

    def choose(title, options, **kwargs):
        action = next(actions)
        if action is None:
            assert "redo" not in {item[0] for item in options}
        return action

    monkeypatch.setattr(project, "build_design_spec", lambda spec: {"die": Mock()})
    explore(project, choose, Mock(), back="back", show=Mock(),
            favorite=tmp_path / "favorite.json")
