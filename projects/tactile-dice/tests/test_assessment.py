from math import sqrt

import cadquery as cq
import pytest

from tactile_dice.assessment import assess_die, summarize_rolls
from tactile_dice.project import build_body, build_design


def test_symmetric_cube_and_rest_directions():
    cube = cq.Workplane("XY").box(16, 16, 16).val()
    report = assess_die(cube, cube, 16)
    assert report["offset_mm"] == pytest.approx(0, abs=1e-8)
    assert report["mark_removed_fraction"] == pytest.approx(0)
    assert not report["offset_review_suggested"]
    rows = report["rest_samples"]
    assert len(rows) == 26
    assert len({tuple(row["downward_faces"]) for row in rows}) == 26
    assert all(row["finding"] == ("restoring" if row["kind"] == "face" else "downhill")
               for row in rows)
    assert rows[0]["height_mm"] == pytest.approx(8)


def test_finished_marked_die_mass_orientation_and_size():
    size = "16"
    reference = build_body("mochi-soft", size)
    finished = build_design("mochi-soft", "pips", size=size)["die"]
    report = assess_die(finished, reference, int(size))
    assert report["finished_volume_mm3"] == pytest.approx(3820.845, abs=0.1)
    x, y, z = report["center_of_mass_mm"]
    assert x > 0
    assert y == pytest.approx(3*x, rel=0.01)
    assert z == pytest.approx(5*x, rel=0.01)
    assert report["offset_mm"] == pytest.approx(sqrt(x*x+y*y+z*z))
    assert report["offset_fraction_of_size"] == pytest.approx(report["offset_mm"] / 16)
    assert report["mark_removed_fraction"] > 0
    assert all(row["finding"] == "restoring" for row in report["rest_samples"][:6])


def test_offset_screen_is_advisory():
    cube = cq.Workplane("XY").box(16, 16, 16).val()
    shifted = cube.translate((0.09, 0, 0))
    result = assess_die(shifted, cube, 16)
    assert result["offset_mm"] == pytest.approx(0.09)
    assert result["offset_review_suggested"]


def test_roll_intervals_and_exclusions():
    report = summarize_rolls([30]*6, cocked=3, off_tray=2)
    assert report["attempts"] == 185
    assert report["readable_rolls"] == 180
    assert report["faces"][0]["fraction"] == pytest.approx(1/6)
    assert report["faces"][0]["wilson_95"] == pytest.approx([0.11931, 0.22795], abs=1e-5)
    extreme = summarize_rolls([1, 0, 0, 0, 0, 0])
    assert extreme["faces"][0]["wilson_95"][1] == pytest.approx(1)
    assert extreme["faces"][1]["wilson_95"][0] == pytest.approx(0)


@pytest.mark.parametrize("counts, exclusions", [([0]*6, {}), ([1]*5, {}), ([-1]*6, {}),
                                                ([1]*6, {"cocked": -1})])
def test_invalid_rolls(counts, exclusions):
    with pytest.raises(ValueError):
        summarize_rolls(counts, **exclusions)


def test_screen_flags_concerns_without_unmarked_reference():
    from tactile_dice.assessment import screen_die

    cube = cq.Workplane("XY").box(16, 16, 16).val()
    report = screen_die(cube, 16)
    assert not report["quality_notes"]
    assert "body_volume_mm3" not in report
    shifted = screen_die(cube.translate((0.09, 0, 0)), 16)
    assert any("center of mass" in note for note in shifted["quality_notes"])
    sphere = cq.Workplane("XY").sphere(8).val()
    round_report = screen_die(sphere, 16)
    assert any("settles flat" in note for note in round_report["quality_notes"])
    assert any("12 of its 12 edges" in note for note in round_report["quality_notes"])
    assert any("8 of its 8 corners" in note for note in round_report["quality_notes"])


def test_rolls_with_no_clear_top_face_are_recorded():
    report = summarize_rolls([0] * 6, cocked=8, off_tray=2)
    assert report["attempts"] == 10
    assert report["readable_rolls"] == 0
    assert all(row["fraction"] is None and row["wilson_95"] is None for row in report["faces"])


def test_stability_note_uses_readable_top_face():
    from tactile_dice.assessment import quality_notes

    notes = quality_notes({
        "offset_review_suggested": False,
        "rest_samples": [{"kind": "face", "finding": "inconclusive", "downward_faces": [1]}],
    })
    assert "6 facing up" in notes[0]
