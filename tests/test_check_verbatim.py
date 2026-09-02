"""Tests for scripts/check_verbatim.py."""

from __future__ import annotations

from pathlib import Path

from report_annotator import check_verbatim as cv


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_example_originals_match_annotated_reports(example_dir, capsys):
    assert cv.main([str(example_dir / "originals"), str(example_dir / "reports")]) == 0
    out = capsys.readouterr().out
    assert "OK    01_training_log.md  (3 annotations)" in out
    assert "2 file(s) checked, 0 failed" in out


def test_altered_text_is_detected_with_a_diff(tmp_path, capsys):
    write(
        tmp_path / "orig" / "r.md",
        "# T\n\nThe loss went down.\n\n| a | b |\n|---|---|\n| 1 | 2 |\n",
    )
    write(
        tmp_path / "ann" / "r.md",
        "# T\n\n> 🟦 heading note\n\nThe loss went UP.\n\n> 🟦 para note\n\n"
        "| a | b |\n|---|---|\n| 1 | 2 |\n\n> 🟦 table note\n",
    )
    assert cv.main([str(tmp_path / "orig"), str(tmp_path / "ann")]) == 1
    out = capsys.readouterr().out
    assert "FAIL  r.md" in out
    assert "-The loss went down." in out
    assert "+The loss went UP." in out
    assert "1 file(s) checked, 1 failed" in out


def test_strip_keeps_original_blockquotes_and_counts():
    text = (
        "# T\n\n> an original quote\n> second line\n\n> 🟦 note one\n> continued\n\n"
        "para\n\n> 🟦 note two\n"
    )
    stripped, count, warnings = cv.strip_annotations(text)
    assert (count, warnings) == (2, [])
    assert "> an original quote\n> second line" in stripped
    assert "🟦" not in stripped
    assert "para" in stripped


def test_missing_blank_line_after_annotation_is_flagged():
    stripped, count, warnings = cv.strip_annotations("para\n\n> 🟦 note\nnext paragraph\n")
    assert count == 1
    assert "next paragraph" in stripped
    assert len(warnings) == 1
    assert "line 4" in warnings[0]


def test_custom_marker():
    stripped, count, _ = cv.strip_annotations("a\n\n> NOTE: x\n\nb\n\n> 🟦 y\n", marker="NOTE:")
    assert count == 1
    assert "🟦 y" in stripped
    assert "NOTE" not in stripped


def test_directory_mode_reports_missing_annotated_copy(tmp_path, capsys):
    write(tmp_path / "orig" / "a.md", "text\n")
    write(tmp_path / "orig" / "b.md", "text\n")
    write(tmp_path / "ann" / "a.md", "text\n\n> 🟦 note\n")
    write(tmp_path / "ann" / "extra.md", "text\n")
    assert cv.main([str(tmp_path / "orig"), str(tmp_path / "ann")]) == 1
    captured = capsys.readouterr()
    assert "OK    a.md" in captured.out
    assert "FAIL  b.md" in captured.out
    assert "annotated copy missing" in captured.err
    assert "extra.md" in captured.err


def test_no_annotations_found_warns(tmp_path, capsys):
    write(tmp_path / "orig.md", "text\n")
    write(tmp_path / "ann.md", "text\n")
    assert cv.main([str(tmp_path / "orig.md"), str(tmp_path / "ann.md")]) == 0
    assert "no annotations found" in capsys.readouterr().err


def test_strict_mode_sees_blank_line_differences(example_dir):
    original = example_dir / "originals" / "02_ablation.md"
    annotated = example_dir / "reports" / "02_ablation.md"
    lenient = cv.check_pair(original, annotated)
    strict = cv.check_pair(original, annotated, strict=True)
    assert lenient.ok
    assert lenient.annotations == 3
    assert not strict.ok
    assert strict.diff
