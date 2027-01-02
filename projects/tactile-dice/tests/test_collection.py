from dataclasses import replace
import json
from pathlib import Path

from tactile_dice import application, collection, printing, project


def run_picker(monkeypatch, tmp_path, answers):
    replies = iter(answers)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr("builtins.input", lambda prompt: next(replies))
    monkeypatch.setattr(application, "repo_root", lambda: tmp_path)
    assert application.interact("collection", project, "d6") == "back"
    assert list(replies) == []


def test_mixed_collection_prints_each_recipe_once(monkeypatch, tmp_path):
    entries = [item for page in printing.pages() for item in page["designs"]]
    book_die = printing.recipe(entries[0])
    personal = replace(book_die, size="20")
    history = tmp_path / ".tactile-dice" / "history.json"
    history.parent.mkdir()
    original = json.dumps({"current": 0, "designs": [book_die.as_dict(), personal.as_dict()]})
    history.write_text(original)
    # The book choice is already checked when History opens. Add just the other size.
    run_picker(monkeypatch, tmp_path, ["2", "1", "", "h", "1", "", "e"])
    assert history.read_text() == original
    manifest, = tmp_path.rglob("collection.json")
    rows = json.loads(manifest.read_text(encoding="utf-8"))["designs"]
    assert [row["source"] for row in rows] == ["book", "history"]
    assert [row["design"]["size"] for row in rows] == ["16", "20"]
    assert rows[0]["design"]["name"] == entries[0]["name"]
    assert rows[1]["design"]["name"] == "Design 2"
    assert len(list((manifest.parent / "print").glob("*.stl"))) == 2
    import trimesh
    for row in rows:
        for file in row["files"].values():
            assert (manifest.parent / file).is_file()
        supported = trimesh.load_mesh(manifest.parent / row["files"]["print_stl"])
        assert supported.is_volume and supported.body_count == 1
        assert abs(supported.bounds[0, 2]) < .01


def test_failed_export_can_be_edited_and_retried(monkeypatch, tmp_path):
    calls = []
    def write(module, design, folder):
        calls.append(design.name)
        (folder / design.part_name).touch()
        if len(calls) == 2:
            raise ValueError("Could not fit")
        return None, {"quality_notes": []}

    monkeypatch.setattr(application, "write_models", write)
    # Invalid multi-select is atomic. Cancel the second visit, then remove a failed item.
    run_picker(monkeypatch, tmp_path, [
        "h", "2", "3,999", "1,2,1", "", "2", "1", "b", "e", "5", "e"
    ])
    first, second = printing.pages()[0]["designs"][:2]
    assert calls == [first["name"], second["name"], first["name"]]
    saved, = (tmp_path / "build/tactile-dice/collections").iterdir()
    assert len(json.loads((saved / "collection.json").read_text())["designs"]) == 1
    assert not (tmp_path / ".tactile-dice").exists()


def test_book_selection_works_without_readable_history(monkeypatch, tmp_path):
    history = tmp_path / ".tactile-dice" / "history.json"
    history.parent.mkdir()
    history.write_text("{")
    run_picker(monkeypatch, tmp_path, ["h", "2", "/linen", "23", "", "b", "1"])
    assert history.read_text() == "{"
    assert not (tmp_path / "build").exists()
