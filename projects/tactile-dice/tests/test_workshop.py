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
    lines = drawing("numbers", "hearts")
    xs, ys = zip(*(point for line in lines for point in line))
    assert max(xs) - min(xs) > 1
    assert max(ys) - min(ys) > 1


def test_print_current_reuses_preview(tmp_path, monkeypatch):
    spec = printing.recipe(printing.pages()[0]["designs"][0])
    shown = []
    monkeypatch.setattr(printing, "show_pdf", shown.append)
    monkeypatch.setattr(project, "build_preview_spec", lambda _: pytest.fail("rebuilt preview"))
    import cadquery as cq
    printing.print_current(tmp_path, spec, [("Body", cq.Workplane("XY").box(16, 16, 16).val(), "#E8E1D3")])
    path, = shown
    assert path.read_bytes().startswith(b"%PDF")


def test_paper_shading_keeps_front_motif_and_hides_rear_one():
    import cadquery as cq
    from tactile_dice.portrait import render

    def cube(x, size):
        return cq.Workplane("XY").box(size, size, size).val().translate((x, 0, 0))

    groups = [("Body", cube(0, 10), "#E8E1D3"), ("Markings", cube(-6, 2), "#397B80")]
    back = render(groups, pixels=64, direction=(1, 0, 0))
    front = render(groups, pixels=64, direction=(-1, 0, 0))
    r, g, b = back.getpixel((32, 32))
    assert r > g > b
    r, g, b = front.getpixel((32, 32))
    assert r < g and r < b


def test_one_design_builds_only_the_selected_portrait(tmp_path, monkeypatch):
    import cadquery as cq

    actions = iter(["one", "back", "one", "0"])
    built, shown = [], []

    def preview(spec):
        built.append(spec)
        cube = cq.Workplane("XY").box(16, 16, 16).val()
        return cube, [("Body", cube, "#E8E1D3")]

    monkeypatch.setattr(project, "build_preview_spec", preview)
    monkeypatch.setattr(printing, "show_pdf", shown.append)
    printing.workshop(tmp_path, lambda *args, **kwargs: next(actions), "back")
    first = printing.pages()[0]["designs"][0]
    assert built == [printing.recipe(first)]
    assert shown == [tmp_path / (first["name"].replace(" ", "-") + ".pdf")]
    assert shown[0].read_bytes().startswith(b"%PDF")


def test_print_details_and_wrapping(monkeypatch):
    from reportlab.pdfbase.pdfmetrics import stringWidth

    answers = iter(["", "", "/back", "Night tide", "W" * 160])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    assert printing.print_details() == {"name": "", "description": ""}
    assert printing.print_details() is None
    details = printing.print_details()
    assert details["name"] == "Night tide"
    lines = printing.caption_lines(details["description"], 274)
    assert "".join(lines) == details["description"]
    assert all(stringWidth(line, "Times-Italic", 13) <= 274 for line in lines)


def test_selection_back_returns_to_paper_menu(tmp_path):
    actions = iter(["choices", "back", None])
    assert printing.workshop(tmp_path, lambda *a, **k: next(actions), "back") == "quit"


def test_buildable_cards_match_the_book():
    import tomllib

    with (printing.ROOT / "cards.toml").open("rb") as handle:
        cards = tomllib.load(handle)["card"]
    entries = [item for spread in printing.pages() for item in spread["designs"]]
    book = {entry["name"]: printing.recipe(entry) for entry in entries}
    assert len(book) == len(entries)
    for card in cards:
        if card["status"] == "buildable":
            assert card["evidence"]
            assert book[card["name"]] == printing.recipe(card["characteristics"])


def test_paper_samples_use_the_illustrated_palette():
    from tactile_dice.preview import PALETTE

    for trait, key, name in (("corner", "dimples", "Corners"), ("edge", "saddle", "Edges")):
        groups = drawing(trait, key)
        assert [(label, color) for label, _, color in groups] == [
            ("Body", PALETTE["Body"][0]), (name, PALETTE[name][0])]


def test_texture_sheet_shows_the_whole_face():
    from tactile_dice.portrait import render

    groups = drawing("texture", "quilted")
    assert [label for label, _, _ in groups] == ["Body", "Texture"]
    image = render(groups, pixels=96, direction=(0, 0, 1))
    center = image.crop((30, 30, 66, 66))
    pixels = (center.getpixel((x, y)) for y in range(center.height) for x in range(center.width))
    assert any(r - b > 50 for r, g, b in pixels)
