from pathlib import Path
import json
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[3]
from cad_workspace.cli import main
from tactile_dice import application as cli


def run_cli(*args: str, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "cad_workspace", *args],
        cwd=ROOT,
        input=input_text,
        capture_output=True,
        text=True,
        check=False,
    )


def test_cli_lists_friendly_choices_and_script_ids() -> None:
    result = run_cli("list", "tactile-dice")

    assert result.returncode == 0, result.stderr
    assert "Tactile Dice" in result.stdout
    assert "Starting designs:" in result.stdout
    assert "Mochi" in result.stdout
    assert "Build-your-own settings:" in result.stdout
    assert "Shape:" in result.stdout
    assert "Edges:" in result.stdout
    assert "Corners:" in result.stdout
    assert "Faces:" in result.stdout
    assert "[id: mochi-soft]" in result.stdout
    assert "Numbers:" in result.stdout
    assert "Paws" in result.stdout
    assert "[id: hearts]" in result.stdout
    assert "[id: recessed-hearts]" not in result.stdout
    assert "[id: bubbles]" not in result.stdout
    assert "[id: buttons]" not in result.stdout.split("Numbers:", 1)[1]
    assert "Number depth:" in result.stdout
    assert "Shallow" in result.stdout
    assert "[id: bold]" in result.stdout
    assert "--handoff" in result.stdout
    assert "--vary intensity" in result.stdout
    assert "--vary surprise" in result.stdout
    assert "cad rolls tactile-dice" in result.stdout
    from tactile_dice import project
    for options in (project.body_options(), project.base_options(), project.edge_options(),
                    project.corner_options(), project.face_options(), project.texture_options(),
                    project.mark_options(), project.intensity_options()):
        for key, _, _ in options:
            assert f"[id: {key}]" in result.stdout
    assert "Sizes (mm): " + ", ".join(project.SIZE_OPTIONS) in result.stdout


def test_book_returns_to_the_two_activity_menu():
    result = run_cli(input_text="1\n2\nb\nq\n")
    assert result.returncode == 0, result.stderr
    assert result.stdout.count("1) Designer") == 2
    assert result.stdout.count("2) Inspiration Book") == 2
    for removed in ("Make print files", "Create prototype batch", "Review physical roll results"):
        assert removed not in result.stdout


def test_search_by_detail_and_browse_without_building():
    from tactile_dice import printing
    entries = [item for page in printing.pages() for item in page["designs"]]
    index = next(i for i, entry in enumerate(entries) if entry["name"].endswith("s Cushion")
                 and entry.get("texture") == "linen")
    result = run_cli(input_text=f"1\n2\n/linen\n{index+1}\nn\np\nq\n")
    assert result.returncode == 0, result.stderr
    filtered = result.stdout.split("matching 'linen'", 1)[1].split("Choose any", 1)[0]
    assert "The Tailor" in filtered and "Catnap" not in filtered
    assert entries[(index+1) % len(entries)]["name"] + " · " in result.stdout
    assert "Export print files" in result.stdout and "STEP" in result.stdout
    assert "Building " not in result.stdout


def test_cli_help_uses_trait_language_and_output_modes() -> None:
    result = run_cli("export", "tactile-dice", "--help")
    normalized_help = " ".join(result.stdout.split())

    assert result.returncode == 0
    assert "--base" in result.stdout
    assert "--edge" in result.stdout
    assert "--corner" in result.stdout
    assert "--face" in result.stdout
    assert "--numbers" in result.stdout
    assert "--marks" not in result.stdout
    assert "--intensity" in result.stdout
    assert "--texture" in result.stdout
    assert "--size" in result.stdout
    assert "--assess" not in result.stdout
    assert "--size-trial" not in result.stdout
    assert "--handoff" in result.stdout
    batch_help = " ".join(run_cli("batch", "tactile-dice", "--help").stdout.split())
    assert "--vary {base,edge,corner,face,texture,coverage,strength,numbers,size,intensity,surprise}" in batch_help
    assert "one setting" in batch_help
    assert "one axis" not in normalized_help


def test_unavailable_scripted_batch_fails_before_geometry():
    result = run_cli("batch", "tactile-dice", "--base", "pebble", "--numbers", "paws", "--vary", "strength")
    assert result.returncode == 2
    assert "No compatible alternatives for Texture depth" in result.stderr
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize("body_args", [
    ("--body", "custom--balanced--channels--plain--plain"),
    ("--base", "balanced", "--edge", "channels"),
    ("--body", "edge-channel"),
])
def test_scripted_batches_accept_custom_or_preset_baselines(monkeypatch, tmp_path, body_args, capsys):
    # Intercept only CAD export. Exercise parsing, batch planning, candidate
    # directories, plate copies, and the actual summary writer.
    import tactile_dice.project
    monkeypatch.setattr(cli, "repo_root", lambda: tmp_path)

    def fake_handoff(module, body, numbers, intensity, *, size, output, announce):
        assert size == "16"
        path = output / "print" / "showcase.stl"
        path.parent.mkdir(parents=True)
        path.write_bytes(body.encode())
        notes = ["Check rests."] if "pockets" in body else []
        (output / "manifest.json").write_text(json.dumps({"quality_screen": {"quality_notes": notes}}))
        return output

    monkeypatch.setattr(cli, "create_handoff", fake_handoff)
    assert main(["batch", "tactile-dice", *body_args, "--numbers", "pips", "--vary", "corner"]) == 0
    (manifest,) = tmp_path.rglob("batch.json")
    batch = json.loads(manifest.read_text(encoding="utf-8"))
    assert batch["requested_trait"] == batch["varied_trait"] == "corner"
    baseline, *alternatives = batch["candidates"]
    assert len(alternatives) == len(tactile_dice.project.CORNER_OPTIONS) - 1
    variant = next(c for c in alternatives if "--pockets--" in c["design"]["body"])
    assert baseline["label"] == "A"
    assert baseline["design"] == batch["baseline"]
    assert variant["design"]["body"] == "custom--balanced--channels--pockets--plain"
    assert variant["design"]["number_style"] == "pips"
    assert variant["design"]["intensity"] == "standard"
    assert variant["quality_notes"] == ["Check rests."]
    assert "CAD check: Check rests." in capsys.readouterr().out
    for candidate in batch["candidates"]:
        assert candidate["handoff_dir"] == f"candidates/{candidate['label']}"
        assert candidate["plate_stl"] == f"plate/{candidate['label']}.stl"
        assert (manifest.parent / candidate["handoff_dir"] / "manifest.json").is_file()
        plate = manifest.parent / candidate["plate_stl"]
        assert plate.read_bytes() == candidate["design"]["body"].encode()


def test_size_trial_exports_supported_candidates(monkeypatch, tmp_path):
    import trimesh
    import tactile_dice.project

    monkeypatch.setattr(cli, "repo_root", lambda: tmp_path)
    assert main(["batch", "tactile-dice", "--body", "mochi-soft", "--size", "24", "--vary", "size"]) == 0
    (manifest,) = tmp_path.rglob("batch.json")
    entries = json.loads(manifest.read_text())["candidates"]
    assert [entry["design"]["size"] for entry in entries] == ["24", "20", "16"]
    for entry in entries:
        folder = manifest.parent / entry["handoff_dir"]
        die = trimesh.load_mesh(folder / "stl/die.stl")
        assert die.extents == pytest.approx([int(entry["design"]["size"])] * 3, abs=0.01)
        assert die.is_volume
        assert (folder / "step/die.step").is_file()
        supported = trimesh.load_mesh(manifest.parent / entry["plate_stl"])
        assert supported.is_volume and supported.body_count == 1
        assert supported.bounds[0, 2] == pytest.approx(0, abs=0.01)


def test_scripted_traits_and_explorer_use_blueprint_defaults(monkeypatch):
    from tactile_dice import project
    from unittest.mock import Mock

    handoff = Mock()
    explorer = Mock(return_value=0)
    batch = Mock()
    monkeypatch.setattr(cli, "create_handoff", handoff)
    monkeypatch.setattr(cli, "run_explorer", explorer)
    monkeypatch.setattr(cli, "create_prototype_batch", batch)
    assert main(["export", "tactile-dice", "--size", "20", "--handoff"]) == 0
    handoff.assert_called_once_with(project, "custom--mochi--plain--plain--plain",
                                    "pips", "standard", size="20")
    assert main(["batch", "tactile-dice", "--vary", "size"]) == 0
    batch.assert_called_once_with(project, "custom--mochi--plain--plain--plain",
                                  "pips", "standard", "size", size="16", resolved_trait="size")
    assert main(["design", "tactile-dice", "--base", "balanced", "--texture", "woven", "--numbers", "paws",
                     "--intensity", "bold", "--size", "24"]) == 0
    assert explorer.call_args.kwargs["initial"] == project.DesignSpec(
        project.make_custom_body_slug("balanced", texture="woven"), "paws", "bold", "24")
    assert main(["design", "tactile-dice"]) == 0
    assert explorer.call_args.kwargs["initial"] is None


def test_roll_counts_cli():
    result = run_cli("rolls", "tactile-dice", *["30"]*6, "--cocked", "2")
    assert result.returncode == 0, result.stderr
    assert "Readable rolls: 180 of 182" in result.stdout
    assert "Unclear top face: 2" in result.stdout
    assert "16.7%" in result.stdout
    assert "11.9%–22.8%" in result.stdout
    unsuccessful = run_cli("rolls", "tactile-dice", *["0"]*6, "--cocked", "2")
    assert unsuccessful.returncode == 0, unsuccessful.stderr
    assert "Readable rolls: 0 of 2" in unsuccessful.stdout
    assert "cannot be calculated" in unsuccessful.stdout
    assert run_cli("rolls", "tactile-dice", *["0"]*6).returncode == 2


def test_handoff_and_raw_export_screen_the_built_solid(monkeypatch, tmp_path, capsys):
    import cadquery as cq
    from tactile_dice import project
    from unittest.mock import Mock

    from cad_workspace import export as export_project
    monkeypatch.setattr(cli, "repo_root", lambda: tmp_path)
    monkeypatch.setattr(export_project, "repo_root", lambda: tmp_path)
    cube = cq.Workplane("XY").box(16, 16, 16).val().translate((0.09, 0, 0))
    build = Mock(return_value={"die": cube})
    monkeypatch.setattr(project, "build", build)
    def fake_export(parts, destination):
        assert parts["die"] is build.return_value["die"]
        destination.mkdir(parents=True, exist_ok=True)
        return destination
    monkeypatch.setattr(cli, "export_parts", fake_export)
    monkeypatch.setattr(export_project, "export_parts", fake_export)
    monkeypatch.setattr(cli, "export_showcase_stl", lambda die, destination, **kwargs:
                        destination / "print" / "showcase.stl")

    output = cli.create_handoff(project, "mochi-soft", "pips", size="16")
    manifest = json.loads((output / "manifest.json").read_text())
    assert manifest["quality_screen"]["offset_review_suggested"]
    assert "CAD check: The center of mass" in capsys.readouterr().out
    assert build.call_count == 1

    cli.create_handoff(project, "mochi-soft", "pips", size="16",
                       prepared=(cube, manifest["quality_screen"]))
    assert "CAD check: The center of mass" in capsys.readouterr().out
    assert build.call_count == 1

    output = cli.export_design(project, "mochi-soft", "pips", size="16")
    report = json.loads((output / "quality.json").read_text())
    assert report["offset_review_suggested"]
    assert "CAD check: The center of mass" in capsys.readouterr().out
    assert build.call_count == 2

    # Generic exports share the same directory and must refresh the report.
    build.return_value = {"die": cq.Workplane("XY").box(16, 16, 16).val()}
    refreshed = export_project.export_design(
        project, "tactile-dice", "d6", {"body": "mochi-soft", "size": "16"})
    assert refreshed == output
    assert not json.loads((refreshed / "quality.json").read_text())["offset_review_suggested"]
    assert build.call_count == 3


def test_failed_rebuild_keeps_complete_batch(monkeypatch, tmp_path):
    from tactile_dice import project

    monkeypatch.setattr(cli, "repo_root", lambda: tmp_path)
    def batch():
        return cli.create_prototype_batch(project, "facet", "pips", "standard", "size",
                                          size="16", announce=False)

    def write(module, api, output, *args):
        (output / "batch.json").write_text("original")
        return []

    monkeypatch.setattr(cli, "_write_candidates", write)
    saved = batch()

    def fail(module, api, output, *args):
        (output / "batch.json").write_text("partial")
        raise ValueError("No safe room")

    monkeypatch.setattr(cli, "_write_candidates", fail)
    with pytest.raises(ValueError, match="No safe room"):
        batch()
    assert (saved / "batch.json").read_text() == "original"
    assert list(saved.parent.iterdir()) == [saved]


def test_book_export_uses_named_paths_and_matching_manifest(monkeypatch, tmp_path):
    from unittest.mock import Mock
    from tactile_dice import project

    parts = Mock()
    supported = Mock()
    monkeypatch.setattr(cli, "repo_root", lambda: tmp_path)
    monkeypatch.setattr(cli, "export_parts", parts)
    monkeypatch.setattr(cli, "export_showcase_stl", supported)
    die = object()
    path = cli.create_handoff(project, "mochi-soft", "pips", size="20",
                              name="The Tailor’s Cushion", announce=False,
                              prepared=(die, {"quality_notes": []}))
    assert path.name == "the-tailors-cushion-20mm"
    parts.assert_called_once_with({path.name: die}, path)
    filename = path.name + "-print.stl"
    supported.assert_called_once_with(die, path, size=20, filename=filename)
    data = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
    assert data["design"]["name"] == "The Tailor’s Cushion"
    assert data["files"] == {"stl": f"stl/{path.name}.stl", "step": f"step/{path.name}.step",
                             "print_stl": f"print/{filename}"}
    assert data["manufacturing"]["recommended_print_file"] == f"print/{filename}"
