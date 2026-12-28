"""Exercise exploration without launching a viewer or rebuilding the catalog."""
import random
from pathlib import Path
import sys
from unittest.mock import Mock, ANY
import cadquery as cq

import pytest

from tactile_dice import project
from tactile_dice.blueprints.d6 import variations
from tactile_dice.blueprints.d6.design import DesignSpec

sys.path.append(str(Path(__file__).resolve().parents[1]))
from dice_explorer import describe, explore, load_favorite


def session(monkeypatch, favorite, actions, show):
    steps = iter(actions)
    handoff = Mock()
    build = Mock(side_effect=lambda spec: {"die": cq.Workplane("XY").box(16, 16, 16).val()})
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
    assert saved.number_style == "paws"
    assert build.call_count == 3
    assert len(show.call_args_list[1].args) == 2
    assert len(show.call_args.args) == 1
    handoff.assert_called_once_with(project, saved.body, "paws", "standard", size="16", prepared=ANY)


def test_failed_preview_and_broken_favorite_keep_current(monkeypatch, tmp_path):
    favorite = tmp_path / "favorite.json"
    favorite.write_text("{}", encoding="utf-8")
    show = Mock(side_effect=[None, RuntimeError("offline"), None, None])
    _, handoff = session(monkeypatch, favorite, [
        "numbers", "0", "load", "export", None,
    ], show)
    handoff.assert_called_once_with(project, project.make_custom_body_slug("mochi"),
                                    "pips", "standard", size="16", prepared=ANY)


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
                                    "hearts", "standard", size="16", prepared=ANY)


def test_cancel_restores_pin_and_preserves_redo(monkeypatch, tmp_path):
    show = Mock()
    _, handoff = session(monkeypatch, tmp_path / "favorite.json", [
        "compare", "numbers", "0", "keep", "undo",
        "numbers", "1", "back", "export", "redo", "export", None,
    ], show)
    assert [call.args[2] for call in handoff.call_args_list] == ["pips", "paws"]
    assert len(show.call_args.args) == 2


@pytest.mark.parametrize("decision, expected", [
    ("cancel", "pips"), ("back", "pips"), ("replace", "paws"),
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

    monkeypatch.setattr(project, "build_design_spec", lambda spec: {"die": cq.Workplane("XY").box(16, 16, 16).val()})
    explore(project, choose, Mock(), back="back", show=Mock(),
            favorite=tmp_path / "favorite.json")


def test_catalog_search_and_fixed_action(monkeypatch, capsys):
    """Search the large menu without losing the currently available commit action."""
    from runpy import run_path
    choose = run_path(str(Path(__file__).resolve().parents[1] / "tactile_dice.py"))["choose"]
    options = tuple((f"style-{i}", f"Style {i}", "Whale" if i == 27 else "")
                    for i in range(30)) + (("keep", "Keep this change", ""),)
    answers = iter(["/whale", "28"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    assert choose("Number style", options, allow_back=True, always_show=("keep",)) == "style-27"
    output = capsys.readouterr().out
    assert "Page 1/2" in output
    assert "1 choice matching 'whale'" in output
    assert output.count("Keep this change") == 2


def test_catalog_page_navigation_keeps_original_numbers(monkeypatch):
    from runpy import run_path
    choose = run_path(str(Path(__file__).resolve().parents[1] / "tactile_dice.py"))["choose"]
    options = tuple((f"style-{i}", f"Style {i}", "") for i in range(35))
    answers = iter(["n", "22"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    assert choose("Number style", options, allow_back=True) == "style-21"


def test_catalog_focus_returns_to_current_preview_page(monkeypatch, capsys):
    from runpy import run_path
    choose = run_path(str(Path(__file__).resolve().parents[1] / "tactile_dice.py"))["choose"]
    options = tuple((f"style-{i}", f"Style {i}", "") for i in range(35))
    monkeypatch.setattr("builtins.input", lambda _: "22")
    assert choose("Number style", options, allow_back=True, focus="style-21") == "style-21"
    assert "Page 2/2" in capsys.readouterr().out


def test_size_survives_preset_save_and_export(monkeypatch, tmp_path):
    favorite = tmp_path / "favorite.json"
    _, handoff = session(monkeypatch, favorite, [
        "size", "1", "keep", "preset", "facet", "save", "export", None,
    ], Mock())
    assert load_favorite(project, favorite).size == "20"
    assert handoff.call_args.kwargs["size"] == "20"


def test_preview_warns_for_current_candidate_and_reuses_cached_screen(monkeypatch, tmp_path, capsys):
    import dice_explorer
    from tactile_dice.assessment import screen_die

    evaluate = Mock(wraps=screen_die)
    monkeypatch.setattr(dice_explorer, "screen_die", evaluate)
    steps = iter(["numbers", "0", "keep", "undo", "redo", None])
    cube = cq.Workplane("XY").box(16, 16, 16).val()
    monkeypatch.setattr(project, "build_design_spec", lambda spec: {
        "die": cube if spec.number_style == "pips" else cube.translate((0.09, 0, 0)),
    })
    explore(project, lambda *args, **kwargs: next(steps), Mock(),
            back="back", favorite=tmp_path / "favorite.json", show=Mock())
    assert evaluate.call_count == 2
    assert "B · CAD check: The center of mass" in capsys.readouterr().out


def test_explorer_reaches_every_public_body_via_presets_and_trait_edits():
    from tactile_dice.blueprints.d6.body import resolve_body_spec

    expected = {body.slug for body in project.public_custom_body_specs()}
    pending = [DesignSpec(resolve_body_spec(name).slug, "pips")
               for name in project.BODY_OPTIONS]
    visited = set()
    while pending:
        spec = pending.pop()
        if spec.body in visited:
            continue
        visited.add(spec.body)
        for trait in variations.available_traits(spec):
            if trait in variations.BODY_TRAITS:
                pending.extend(candidate for candidate in variations.variation_specs(spec, trait)[1:]
                               if candidate.body not in visited)
    assert visited == expected


def test_explorer_starts_with_selected_design(monkeypatch, tmp_path):
    initial = DesignSpec(project.make_custom_body_slug("balanced", texture="woven"),
                         "paws", "bold", "24")
    build = Mock(return_value={"die": cq.Workplane("XY").box(24, 24, 24).val()})
    monkeypatch.setattr(project, "build_design_spec", build)
    explore(project, lambda *args, **kwargs: None, Mock(), back="back",
            favorite=tmp_path / "favorite.json", show=Mock(), initial=initial)
    build.assert_called_once_with(initial)
