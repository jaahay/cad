import pytest
from tactile_dice import printing, project
from tactile_dice.print_drawings import drawing


def test_book_uses_resolvable_designs():
    for spread in printing.pages():
        assert len(spread["designs"]) == 3
        for entry in spread["designs"]:
            spec = printing.recipe(entry)
            assert project.resolve_design("d6", spec.as_dict()) == spec.as_dict()


def test_heart_outline_has_area():
    lines, _ = drawing("numbers", "hearts")
    xs, ys = zip(*(point for line in lines for point in line))
    assert max(xs) - min(xs) > 1
    assert max(ys) - min(ys) > 1


def test_print_current_reuses_preview(tmp_path, monkeypatch):
    spec = printing.recipe(printing.pages()[0]["designs"][0])
    shown = []
    monkeypatch.setattr(printing, "show_pdf", shown.append)
    monkeypatch.setattr(project, "build_design_spec", lambda _: pytest.fail("rebuilt preview"))
    import cadquery as cq
    printing.print_current(tmp_path, spec, cq.Workplane("XY").box(16, 16, 16).val())
    path, = shown
    assert path.read_bytes().startswith(b"%PDF")
