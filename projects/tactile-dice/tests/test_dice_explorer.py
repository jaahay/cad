"""Exercise exploration without opening a viewer or rebuilding the catalog."""
import json
import random
from unittest.mock import Mock, ANY

import cadquery as cq
import pytest
from ocp_vscode import Camera, Render

from tactile_dice import project
from tactile_dice.blueprints.d6 import variations
from tactile_dice.blueprints.d6.design import DesignSpec

from tactile_dice.explorer import describe, explore, History, history_lock, deliver_scene


def session(monkeypatch, path, actions, show, initial=None, *, check_preview=None):
    steps = iter(actions)
    handoff = Mock()
    def preview(spec):
        if check_preview:
            check_preview(spec)
        cube = cq.Workplane("XY").box(int(spec.size), int(spec.size), int(spec.size)).val()
        return cube, (("Body", cube, "#E8E1D3"),)
    build = Mock(side_effect=preview)
    monkeypatch.setattr(project, "build_preview_spec", build)

    def choose(title, options, **kwargs):
        choice = next(steps)
        if choice is not None and choice != "back" and not choice.startswith("goto:"):
            assert choice in [row[0] for row in options]
        return choice

    # A status query reports a model sequence updated by the viewer after show.
    explore(project, choose, handoff, back="back", show=show,
            status=lambda: {"model_seq": show.call_count},
            history_path=path, initial=initial)
    assert list(steps) == []
    return build, handoff


def test_explicit_comparison_and_non_destructive_history(monkeypatch, tmp_path):
    path = tmp_path / "history.json"
    show = Mock()
    _, handoff = session(monkeypatch, path, [
        "finish", "reference", "numbers", "1", "size", "1", "previous",
        "preset", "facet", "history", "2", "export", "clear", None,
    ], show)
    history = History(project, path)
    assert len(history.designs) == 4
    assert history.designs[2].number_style == "paws"
    assert history.designs[2].size == "20"
    assert history.index == 2
    assert len(show.call_args_list[0].args) == 1
    assert len(show.call_args_list[1].args) == 2
    assert len(show.call_args.args) == 1
    assert show.call_args_list[1].kwargs["names"] == ["Reference Body", "Current Body"]
    assert show.call_args_list[1].kwargs["colors"] == ["#E8E1D3", "#E8E1D3"]
    assert show.call_args_list[1].kwargs["modes"] == [Render.FACES, Render.FACES]
    assert show.call_args.kwargs["modes"] == [Render.FACES]
    assert show.call_args.kwargs["reset_camera"] == Camera.RESET
    handoff.assert_called_once_with(project, history.designs[2].body, "paws",
                                    "standard", size="20", prepared=ANY)


def test_choose_saved_design_and_no_duplicate_designs(monkeypatch, tmp_path):
    path = tmp_path / "history.json"
    session(monkeypatch, path, ["finish", "numbers", "1", None], Mock())
    _, handoff = session(monkeypatch, path, ["1", "export", "new", "finish", "next", "export", None], Mock())
    assert [call.args[2] for call in handoff.call_args_list] == ["paws", "paws"]
    assert len(History(project, path).designs) == 2


def test_failed_preview_retains_current_and_history(monkeypatch, tmp_path):
    path = tmp_path / "history.json"
    show = Mock(side_effect=[None, RuntimeError("offline"), None])
    _, handoff = session(monkeypatch, path, ["finish", "numbers", "1", "back", "export", None], show)
    assert len(History(project, path).designs) == 1
    assert handoff.call_args.args[2] == "pips"


def test_import_previous_favorite(monkeypatch, tmp_path):
    path = tmp_path / "history.json"
    favorite = tmp_path / "favorite.json"
    favorite.write_text(json.dumps({"body": "facet", "number_style": "paws",
                                    "intensity": "standard"}), encoding="utf-8")
    _, handoff = session(monkeypatch, path, ["0", "export", None], Mock())
    assert handoff.call_args.args[2] == "paws"
    assert handoff.call_args.kwargs["size"] == "24"
    assert favorite.exists()


def test_corrupt_history_is_preserved(monkeypatch, tmp_path):
    path = tmp_path / "history.json"
    path.write_text("broken", encoding="utf-8")
    show = Mock()
    session(monkeypatch, path, [], show)
    assert path.read_text(encoding="utf-8") == "broken"
    show.assert_not_called()


def test_surprise_scope():
    initial = DesignSpec(project.make_custom_body_slug("balanced"), "paws")
    new = variations.surprise(initial, random.Random(17))
    assert project.resolve_design("d6", new.as_dict()) == new.as_dict()
    assert new != initial
    assert any(sum(describe(project, initial)[k] != describe(project, variations.surprise(
        initial, random.Random(seed)))[k] for k in describe(project, initial)) > 1
               for seed in range(10))
    scoped = variations.surprise(initial, random.Random(17), trait="numbers")
    assert scoped.number_style != initial.number_style
    assert scoped.body == initial.body and scoped.size == initial.size


def test_size_is_ascending_regardless_of_current(monkeypatch, tmp_path):
    initial = DesignSpec(project.make_custom_body_slug("mochi"), "pips", size="24")
    path = tmp_path / "history.json"
    session(monkeypatch, path, ["size", "0", None], Mock(), initial)
    history = History(project, path)
    assert [spec.size for spec in history.designs] == ["24", "16"]


def test_shortcuts(monkeypatch, capsys):
    from tactile_dice.application import choose
    monkeypatch.setattr("builtins.input", lambda _: "S")
    assert choose("Menu", (("surprise", "Surprise me", ""),), allow_back=False) == "surprise"
    assert "[S] Surprise me" in capsys.readouterr().out


def test_catalog_search_and_fixed_action(monkeypatch, capsys):
    """Search the large menu without losing the currently available commit action."""
    from tactile_dice.application import choose
    options = tuple((f"style-{i}", f"Style {i}", "Whale" if i == 27 else "")
                    for i in range(30)) + (("keep", "Keep this change", ""),)
    answers = iter(["/whale", "28"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    assert choose("Numbers", options, allow_back=True, always_show=("keep",)) == "style-27"
    output = capsys.readouterr().out
    assert "Selected Style 27" in output
    assert "Page 1/2" in output
    assert "1 choice matching 'whale'" in output
    assert output.count("Keep this change") == 2


def test_catalog_page_navigation_keeps_original_numbers(monkeypatch):
    from tactile_dice.application import choose
    options = tuple((f"style-{i}", f"Style {i}", "") for i in range(35))
    answers = iter(["n", "22"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    assert choose("Numbers", options, allow_back=True) == "style-21"


def test_catalog_focus_returns_to_current_preview_page(monkeypatch, capsys):
    from tactile_dice.application import choose
    options = tuple((f"style-{i}", f"Style {i}", "") for i in range(35))
    monkeypatch.setattr("builtins.input", lambda _: "22")
    assert choose("Numbers", options, allow_back=True, focus="style-21") == "style-21"
    assert "Page 2/2" in capsys.readouterr().out


def test_explorer_reaches_every_public_body_via_presets_and_trait_edits():
    from tactile_dice.blueprints.d6.body import resolve_body_spec

    expected = {body.slug for body in project.public_custom_body_specs()}
    pending = [DesignSpec(resolve_body_spec(name).slug, "pips")
               for name in project.BODY_OPTIONS]
    visited = set()
    expanded = set()
    while pending:
        spec = pending.pop()
        if spec.body in visited:
            continue
        visited.add(spec.body)
        for trait in variations.available_traits(spec):
            if trait in variations.BODY_TRAITS:
                # Every sibling reaches the same family. Expand it only once.
                body = resolve_body_spec(spec.body)
                family = (trait, tuple(getattr(body, key) for key in variations.BODY_TRAITS if key != trait))
                if family in expanded:
                    continue
                expanded.add(family)
                pending.extend(candidate for candidate in variations.variation_specs(spec, trait)[1:]
                               if candidate.body not in visited)
    assert visited == expected


@pytest.mark.parametrize("payload", [
    {"designs": [{}], "current": 0},
    {"designs": [None], "current": 0},
    {"designs": [{"body": "facet", "number_style": "pips",
                   "intensity": "standard", "size": "16"}], "current": 0.5},
    {"designs": [{"body": "facet", "number_style": "pips",
                   "intensity": "standard", "size": "16"}], "current": True},
])
def test_malformed_history_never_overwritten(monkeypatch, tmp_path, payload):
    path = tmp_path / "history.json"
    original = json.dumps(payload)
    path.write_text(original, encoding="utf-8")
    show = Mock()
    session(monkeypatch, path, [], show)
    assert path.read_text(encoding="utf-8") == original
    show.assert_not_called()


def test_single_session_owns_history(monkeypatch, tmp_path):
    path = tmp_path / "history.json"
    show = Mock()
    with history_lock(path):
        session(monkeypatch, path, [], show)
        show.assert_not_called()
        assert not path.exists()
    session(monkeypatch, path, ["finish", None], show)
    assert path.exists()


def test_cancel_first_build_does_not_save_partial_design(monkeypatch, tmp_path):
    path = tmp_path / "history.json"
    session(monkeypatch, path, ["1", "back", None], Mock())
    assert not path.exists()


def test_saved_design_menu_precedes_preview(monkeypatch, tmp_path):
    path = tmp_path / "history.json"
    session(monkeypatch, path, ["finish", "numbers", "1", None], Mock())
    show = Mock()
    session(monkeypatch, path, [None], show)
    show.assert_not_called()
    _, handoff = session(monkeypatch, path, ["new", "back", "0", "export", None], Mock())
    assert handoff.call_args.args[2] == "pips"


def test_guided_linked_edit_requires_confirmation(monkeypatch, tmp_path, capsys):
    path = tmp_path / "history.json"
    # Mochi is too round for pockets. Declining must leave the draft alone.
    show = Mock()
    session(monkeypatch, path, ["0", "1", "0", "10", "back", "10", "apply", "finish", None], show)
    assert show.call_count == 5  # Preview, decline, restore, then preview again after the initial edits.
    output = capsys.readouterr().out
    assert "We can switch to Classic" in output
    assert "pockets would be hard to feel" in output
    assert "Current  16 mm · Mochi" in output and "Next     16 mm · Classic" in output
    saved, = History(project, path).designs
    assert saved.as_dict() == project.resolve_design("d6", {"base": "balanced", "corner": "pockets"})


def test_menu_columns_include_shortcut_and_number_width(monkeypatch, capsys):
    from tactile_dice.application import choose
    rows = tuple((str(i), "Base", "Value") for i in range(14))
    monkeypatch.setattr("builtins.input", lambda _: "q")
    choose("Menu", rows + (("export", "Export print files", "Value"),), allow_back=False)
    lines = [line for line in capsys.readouterr().out.splitlines() if "Value" in line]
    assert len(lines) == 15
    assert len({line.index("Value") for line in lines}) == 1


def test_viewer_return_without_model_acknowledgement_is_failure(monkeypatch):
    from cad_workspace import viewer as dice_explorer
    ticks = iter((0, 11))
    monkeypatch.setattr(dice_explorer, "monotonic", lambda: next(ticks))
    show = Mock(return_value=None)
    with pytest.raises(RuntimeError, match="did not confirm"):
        deliver_scene(show, lambda: {"model_seq": 3}, ())
    show.assert_called_once()


def test_viewer_confirmation_waits_for_model_update(monkeypatch):
    from cad_workspace import viewer as dice_explorer
    monkeypatch.setattr(dice_explorer, "sleep", lambda _: None)
    statuses = iter(({"model_seq": 3}, {"model_seq": 3}, {"model_seq": 4}))
    show = Mock()
    deliver_scene(show, lambda: next(statuses), ())
    show.assert_called_once()


def test_catalog_number_can_be_entered_from_any_page(monkeypatch):
    from tactile_dice.application import choose
    options = tuple(project.mark_options())
    monkeypatch.setattr("builtins.input", lambda _: "24")
    assert choose("Numbers", options, allow_back=True) == options[23][0]


def test_style_numbers_stay_fixed_after_selection(monkeypatch, tmp_path):
    path = tmp_path / "history.json"
    _, handoff = session(monkeypatch, path, [
        "finish", "numbers", "1", "numbers", "0", "export", None,
    ], Mock())
    assert handoff.call_args.args[2] == "pips"


def test_guided_texture_settings_and_backtracking(monkeypatch, tmp_path):
    from tactile_dice.blueprints.d6.body import resolve_body_spec
    path = tmp_path / "history.json"
    # Keep the first seven choices, try Satin, undo coverage, then choose a border.
    session(monkeypatch, path, ["0"] * 7 + ["1", "0", "back", "1", "2", None], Mock())
    saved, = History(project, path).designs
    body = resolve_body_spec(saved.body)
    assert (body.texture, body.coverage, body.strength) == ("satin", "border", "pronounced")


def test_texture_fit_retry_preserves_draft_and_requires_consent(monkeypatch, tmp_path, capsys):
    from tactile_dice.blueprints.d6.body import resolve_body_spec
    from tactile_dice.blueprints.d6.texture import TextureFitError

    def check_preview(spec):
        body = resolve_body_spec(spec.body)
        if body.texture == "woven" and body.coverage == "full":
            raise TextureFitError("No safe room for woven on the 4 face.")

    path = tmp_path / "history.json"
    # Choose Paws, reject the border once, then accept it and finish.
    actions = ["0"] * 5 + ["1", "0", "3", "back", "3", "border", "finish", None]
    session(monkeypatch, path, actions, Mock(), check_preview=check_preview)
    saved, = History(project, path).designs
    assert saved.number_style == "paws"
    assert resolve_body_spec(saved.body).coverage == "border"
    output = capsys.readouterr().out
    assert output.count("No safe room") == 2
    assert "Check the viewer" not in output


def test_redo_last_step_after_first_design(monkeypatch, tmp_path):
    from tactile_dice.blueprints.d6.body import resolve_body_spec

    path = tmp_path / "history.json"
    # Finish untextured, reopen Texture, try Satin, then redo Strength.
    actions = ["0"] * 8 + ["back", "1", "0", "2", "back", "2", None]
    show = Mock()
    session(monkeypatch, path, actions, show)
    assert show.call_args.kwargs["reset_camera"] == Camera.KEEP
    bodies = [resolve_body_spec(spec.body) for spec in History(project, path).designs]
    assert [body.texture for body in bodies] == ["plain", "satin", "satin"]
    assert bodies[1].strength == "pronounced"
    assert bodies[2].strength == "distinct"


def test_back_names_previous_step_during_search(monkeypatch):
    from tactile_dice.application import BACK, choose

    prompts = []
    replies = iter(["n", "/leaf", "b"])

    def respond(prompt):
        prompts.append(prompt)
        return next(replies)

    monkeypatch.setattr("builtins.input", respond)
    rows = tuple((str(i), f"leaf {i}", "") for i in range(25))
    assert choose("Numbers", rows, allow_back=True, back_label="redo Faces") == BACK
    assert len(prompts) == 3
    assert all("B to redo Faces" in prompt for prompt in prompts)


def test_close_tilt_results_identify_the_contact():
    from tactile_dice.assessment import quality_notes

    notes = quality_notes({"offset_review_suggested": False, "rest_samples": [
        {"kind": "edge", "downward_faces": [1, 2], "finding": "inconclusive"},
        {"kind": "edge", "downward_faces": [2, 4], "finding": "downhill"},
    ]})
    assert len(notes) == 1
    assert "edge 1–2 down" in notes[0]
    assert "2–4" not in notes[0]


def test_failed_save_keeps_finished_draft_across_restart(monkeypatch, tmp_path):
    path = tmp_path / "history.json"
    visit = History.visit

    def save(history, design):
        if design.size == "24":
            raise OSError("disk full")
        visit(history, design)

    monkeypatch.setattr(History, "visit", save)
    actions = ["1", "finish", "new", "2", "0", "finish", "continue", "export", None]
    _, handoff = session(monkeypatch, path, actions, Mock())
    assert handoff.call_args.kwargs["size"] == "24"
    assert [spec.size for spec in History(project, path).designs] == ["20"]
    monkeypatch.setattr(History, "visit", visit)
    session(monkeypatch, path, ["resume", "finish", None], Mock())
    assert [spec.size for spec in History(project, path).designs] == ["20", "24"]


def test_builder_keep_and_jump(monkeypatch, tmp_path):
    from tactile_dice.application import choose

    replies = iter(["", "G4", "G2", "G base", "G shape", "G", "2", "G", "B", "1"])
    monkeypatch.setattr("builtins.input", lambda _: next(replies))
    options = (("0", "Small", ""), ("1", "Large", ""))
    steps = (("size", "Size", "20 mm"), ("base", "Shape", "Mochi"))
    assert choose("Size", options, allow_back=True, default="1") == "1"
    for _ in range(4):
        assert choose("Size", options, allow_back=True, steps=steps) == "goto:base"
    assert choose("Size", options, allow_back=True, steps=steps) == "0"
    path = tmp_path / "history.json"
    actions = ["1", "1", "goto:numbers", "1", "goto:size", "0", "finish",
               "goto:base", "0", "finish", "back", "finish", None]
    session(monkeypatch, path, actions, Mock())
    saved, = History(project, path).designs
    assert saved.as_dict() == project.resolve_design("d6", {"base": "mochi", "size": "16", "number_style": "paws"})


def test_history_dimensions_line_up():
    from tactile_dice.explorer import aligned_summaries

    designs = [DesignSpec(**project.resolve_design("d6", {"base": base, "edge": edge}))
               for base, edge in (("balanced", "ribs"), ("mochi", "plain"))]
    a, b = aligned_summaries(project, designs)
    assert [i for i, c in enumerate(a) if c == "·"] == [i for i, c in enumerate(b) if c == "·"]


def test_linked_choices_keep_the_most_settings_in_catalogue_order():
    from tactile_dice.blueprints.d6.body import BodySpec, closest_bodies, public_body_specs

    body = BodySpec(base="mochi", edge="rope", corner="shells", texture="linen")
    # A frame needs a different base and a clear border. The other features fit.
    options = {item.face: item for item in closest_bodies(body, "face")}
    assert options["frame"] == BodySpec(base="balanced", edge="rope", corner="shells", face="frame")
    # Verify the tie-break on a second edit against the straightforward search.
    expected = min((item for item in public_body_specs() if item.base == "barrel"),
                   key=lambda item: sum(getattr(item, k) != getattr(body, k)
                                        for k in variations.BODY_TRAITS))
    assert next(item for item in closest_bodies(body, "base") if item.base == "barrel") == expected


def test_view_switches_reuse_the_draft_and_restore_illustration(monkeypatch, tmp_path):
    from tactile_dice.application import choose, BACK
    from tactile_dice.preview import PALETTE

    cube = cq.Workplane("XY").box(16, 16, 16).val()
    def preview(spec):
        names = ["Body", "Markings"]
        if describe(project, spec)["edge"] == "Channels":
            names.insert(1, "Edges")
        return cube, [(name, cube, PALETTE[name][0]) for name in names]

    build = Mock(side_effect=preview)
    monkeypatch.setattr(project, "build_preview_spec", build)
    # Select Channels, inspect single colour and Natural, then complete the draft.
    inputs = iter(["", "", "2", "v", "3", "v", "2", "v", "1", "g shape", "8", "q"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))
    show = Mock()
    path = tmp_path / "history.json"
    explore(project, choose, Mock(), back=BACK, show=show, history_path=path,
            status=lambda: {"model_seq": show.call_count})
    assert build.call_count == 2
    assert len(History(project, path).designs) == 1
    ivory, teal = PALETTE["Body"][0], PALETTE["Markings"][0]
    views = [call.kwargs["colors"] for call in show.call_args_list]
    assert [ivory, PALETTE["Edges"][1], teal] in views
    assert [ivory] * 3 in views
    assert [ivory, ivory, teal] in views
    assert views[-1] == [ivory, PALETTE["Edges"][0], teal]


def test_texture_numbers_stay_fixed_when_revisiting_another_page(monkeypatch, tmp_path, capsys):
    from tactile_dice.application import choose, BACK

    cube = cq.Workplane("XY").box(16, 16, 16).val()
    monkeypatch.setattr(project, "build_preview_spec",
                        lambda spec: (cube, (("Body", cube, "#E8E1D3"),)))
    replies = iter(["g texture", "40", "3", "8", "15", "q"])
    monkeypatch.setattr("builtins.input", lambda _: next(replies))
    show = Mock()
    path = tmp_path / "history.json"
    explore(project, choose, Mock(), back=BACK, show=show, history_path=path,
            status=lambda: {"model_seq": show.call_count})
    assert [describe(project, spec)["texture"] for spec in History(project, path).designs] == [
        "Sunbursts", "Knit"]
    out = capsys.readouterr().out
    assert "Page 2/2" in out and "Selected Sunbursts" in out and "Selected Knit" in out


def test_failed_build_retries_same_selection_and_resumes_step(monkeypatch, tmp_path, capsys):
    path = tmp_path / "history.json"
    attempts = []

    def fail(spec):
        if spec.size == "20":
            attempts.append(spec)
            raise ValueError("null shape")

    session(monkeypatch, path, ["1", "retry", "back", "2", None], Mock(), check_preview=fail)
    assert len(attempts) == 2 and attempts[0] == attempts[1]
    output = capsys.readouterr().out
    assert "Could not build" in output and "3939" not in output
    assert not path.exists()
    session(monkeypatch, path, ["resume", "1", "finish", None], Mock())
    saved, = History(project, path).designs
    assert saved.size == "24" and describe(project, saved)["base"] == "Mochi"
    assert not path.with_suffix(".draft.json").exists()


def test_viewer_retry_reuses_model(monkeypatch, tmp_path, capsys):
    path = tmp_path / "history.json"
    show = Mock(side_effect=[None, RuntimeError("offline"), None])
    build, _ = session(monkeypatch, path, ["1", "retry", "finish", None], show)
    assert build.call_count == 2
    assert History(project, path).designs[0].size == "20"
    output = capsys.readouterr().out
    assert "viewer" in output and "Could not build" not in output


def test_manage_history_keeps_draft_and_open_die(monkeypatch, tmp_path):
    path = tmp_path / "history.json"
    session(monkeypatch, path, ["finish", "size", "1", "new", "2", None], Mock())
    assert len(History(project, path).designs) == 2
    session(monkeypatch, path, ["remove", "1", "back", "remove", "0", "confirm", "0",
                                "history", "erase", "confirm", "back", "export", None], Mock())
    assert not History(project, path).designs
    _, handoff = session(monkeypatch, path, ["resume", "finish", "export", None], Mock())
    assert handoff.call_args.kwargs["size"] == "24"


def test_pebble_menu_shows_descriptions_without_repeated_changes(monkeypatch, tmp_path, capsys):
    from tactile_dice.application import choose, BACK

    replies = iter(["", "6", "q"])
    monkeypatch.setattr("builtins.input", lambda _: next(replies))
    cube = cq.Workplane("XY").box(16, 16, 16).val()
    monkeypatch.setattr(project, "build_preview_spec", lambda spec: (cube, [("Body", cube, "#E8E1D3")]))
    show = Mock()
    explore(project, choose, Mock(), back=BACK, show=show, history_path=tmp_path / "history.json",
            status=lambda: {"model_seq": show.call_count})
    output = capsys.readouterr().out
    assert "Rope" in output and "Pebble" in output and "Also changes" not in output


def test_direct_retry_keeps_accepted_border(monkeypatch, tmp_path):
    from tactile_dice.blueprints.d6.body import resolve_body_spec
    from tactile_dice.blueprints.d6.texture import TextureFitError

    def crowded(spec):
        body = resolve_body_spec(spec.body)
        if body.texture == "woven" and body.coverage == "full":
            raise TextureFitError("Crowded face")

    show = Mock(side_effect=[None, RuntimeError("offline"), None])
    path = tmp_path / "history.json"
    actions = ["finish", "texture", "3", "border", "retry", None]
    session(monkeypatch, path, actions, show, check_preview=crowded)
    result = resolve_body_spec(History(project, path).designs[-1].body)
    assert (result.texture, result.coverage) == ("woven", "border")


def test_resume_after_failed_selection_at_every_step(monkeypatch, tmp_path):
    from tactile_dice.explorer import Draft

    draft = DesignSpec(**project.resolve_design("d6", {"texture": "woven"}))
    for step in describe(project, draft):
        path = tmp_path / step / "history.json"
        checkpoint = Draft(project, path)
        assert checkpoint.update(draft, step)
        attempted = []

        def reject_edit(spec):
            if spec != draft:
                attempted.append(spec)
                raise ValueError("invalid geometry")

        # All menus have a different second choice for this baseline.
        session(monkeypatch, path, ["resume", "1", None], Mock(), check_preview=reject_edit)
        assert len(attempted) == 1, step
        assert Draft(project, path).saved == (draft, step)
        assert not path.exists()


def test_direct_save_failure_and_recovery(monkeypatch, tmp_path):
    from tactile_dice.explorer import Draft

    path = tmp_path / "history.json"
    visit = History.visit

    def save(history, design):
        if design.size == "20" and design.number_style == "pips":
            raise OSError("history unavailable")
        visit(history, design)

    monkeypatch.setattr(History, "visit", save)
    session(monkeypatch, path, ["finish", "size", "1", None], Mock())
    draft, step = Draft(project, path).saved
    assert draft.size == "20" and step == "size"
    session(monkeypatch, path, ["resume", "goto:texture", "finish", None], Mock())
    assert Draft(project, path).saved == (draft, "texture")
    session(monkeypatch, path, ["resume", "finish", "continue", "numbers", "1", None], Mock())
    assert Draft(project, path).saved is None
    assert History(project, path).designs[-1].number_style == "paws"


def test_history_damage_does_not_hide_draft(monkeypatch, tmp_path):
    path = tmp_path / "history.json"
    session(monkeypatch, path, ["1", None], Mock())
    path.write_text("broken", encoding="utf-8")
    _, handoff = session(monkeypatch, path, ["resume", "finish", "continue", "export", None], Mock())
    assert handoff.call_args.kwargs["size"] == "20"
    assert path.read_text(encoding="utf-8") == "broken"


def test_revisiting_steps_does_not_undo_clear(monkeypatch, tmp_path):
    path = tmp_path / "history.json"
    session(monkeypatch, path, ["finish", "history", "erase", "confirm", "back", "finish", None], Mock())
    assert not History(project, path).designs
    assert not path.with_suffix(".draft.json").exists()


def test_remove_every_position_preserves_remaining_order_and_cursor(tmp_path):
    designs = [DesignSpec(project.make_custom_body_slug("balanced"), style)
               for style in list(project.MARK_OPTIONS)[:5]]
    path = tmp_path / "history.json"
    for count in range(1, len(designs) + 1):
        for current in range(count):
            for removed in range(count):
                history = History(project, path)
                history.save(designs[:count], current)
                history.remove(removed)
                loaded = History(project, path)
                expected = designs[:removed] + designs[removed+1:count]
                assert loaded.designs == expected
                if not expected:
                    assert loaded.index == -1
                elif current != removed:
                    assert loaded.designs[loaded.index] == designs[current]
                else:
                    assert loaded.index == min(current, len(expected)-1)


def test_declined_proposal_retries_restoring_original(monkeypatch, tmp_path):
    path = tmp_path / "history.json"
    show = Mock(side_effect=[None, None, None, RuntimeError("offline"), None])
    actions = ["0", "1", "0", "10", "back", "retry", "finish", None]
    session(monkeypatch, path, actions, show)
    assert show.call_count == 5
    assert describe(project, History(project, path).designs[0])["base"] == "Mochi"


def test_failed_direct_edit_save_protects_unrelated_draft(monkeypatch, tmp_path):
    path = tmp_path / "history.json"
    session(monkeypatch, path, ["finish", "new", "2", None], Mock())
    original = path.with_suffix(".draft.json").read_bytes()
    visit = History.visit

    def save(history, spec):
        if spec.size == "20":
            raise OSError("unavailable")
        visit(history, spec)

    monkeypatch.setattr(History, "visit", save)
    session(monkeypatch, path, ["0", "size", "1", "continue", None], Mock())
    assert path.with_suffix(".draft.json").read_bytes() == original
    assert len(History(project, path).designs) == 1
