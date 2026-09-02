"""Tests for scripts/build_annotated_html.py."""

from __future__ import annotations

import base64
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from report_annotator import build_annotated_html as bah

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "build_annotated_html.py"


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_example_renders_reports_tables_and_callouts(example_dir):
    result = bah.build_html(example_dir / "reports")
    assert (result.reports, result.figures, result.warnings) == (2, 0, [])
    assert result.html.count("<table>") == 2
    assert result.html.count('<blockquote class="callout">') == 6
    assert 'id="r-01-training-log"' in result.html
    assert 'id="r-02-ablation"' in result.html
    assert "<summary>01_training_log.md</summary>" in result.html


def test_figures_are_embedded_as_base64_with_captions(example_dir):
    figures = example_dir / "figures"
    result = bah.build_html(
        example_dir / "reports", figures_dir=figures, captions_file=figures / "captions.json"
    )
    assert result.figures == 1
    match = re.search(r'<img src="data:image/png;base64,([A-Za-z0-9+/=]+)"', result.html)
    assert match
    assert base64.b64decode(match.group(1)) == (figures / "demo_rank_ablation.png").read_bytes()
    assert '<div class="cnbox">' in result.html
    assert "sweet spot" in result.html
    assert '<a href="#charts">' in result.html


def test_caption_sidecars(tmp_path, example_dir):
    write(tmp_path / "reports" / "r.md", "# t\n\ntext\n")
    png_bytes = (example_dir / "figures" / "demo_rank_ablation.png").read_bytes()
    figures = tmp_path / "figures"
    figures.mkdir()
    (figures / "a.png").write_bytes(png_bytes)
    (figures / "b.png").write_bytes(png_bytes)
    write(figures / "a.caption.md", "Rendered *markdown* caption")
    write(figures / "b.caption.txt", "Plain <text> & escaped")
    result = bah.build_html(tmp_path / "reports", figures_dir=figures)
    assert result.figures == 2
    assert "<em>markdown</em> caption" in result.html
    assert "Plain &lt;text&gt; &amp; escaped" in result.html


def test_build_is_deterministic(example_dir):
    figures = example_dir / "figures"
    kwargs = {"figures_dir": figures, "captions_file": figures / "captions.json", "title": "Demo"}
    first = bah.build_html(example_dir / "reports", **kwargs).html
    second = bah.build_html(example_dir / "reports", **kwargs).html
    assert first == second


def test_ids_are_slugs_unique_and_deterministic(tmp_path):
    write(tmp_path / "a b.md", "# one\n\ntext\n")
    write(tmp_path / "a-b.md", "# two\n\ntext\n")
    write(tmp_path / "报告.md", "# three\n\ntext\n")
    html = bah.build_html(tmp_path).html
    ids = re.findall(r'<details id="([^"]+)"', html)
    assert ids == ["r-a-b", "r-a-b-2", f"r-{bah.slugify('报告')}"]
    assert all(re.fullmatch(r"[a-z0-9-]+", anchor) for anchor in ids)
    assert re.fullmatch(r"[0-9a-f]{8}", bah.slugify("报告"))
    assert bah.slugify("Ablation — Ränk 8") == "ablation-rank-8"


def test_html_is_escaped_in_title_names_and_groups(tmp_path):
    write(tmp_path / "r&d.md", "# x\n\ntext\n")
    write(tmp_path / "groups.json", '[["Group & <One>", ["r&d.md"]]]')
    html = bah.build_html(
        tmp_path, title="T <b>x</b> & Co", groups_file=tmp_path / "groups.json"
    ).html
    assert "<title>T &lt;b&gt;x&lt;/b&gt; &amp; Co</title>" in html
    assert "<summary>r&amp;d.md</summary>" in html
    assert "<b>Group &amp; &lt;One&gt;</b>" in html
    assert "<b>x</b> & Co" not in html


def test_marker_controls_which_blockquotes_become_callouts(tmp_path):
    write(
        tmp_path / "r.md",
        "# t\n\npara\n\n> original quote\n\n> 🟦 explanation\n\n> NOTE: custom marker\n",
    )
    html = bah.build_html(tmp_path).html
    assert html.count("<blockquote>") == 2
    assert html.count('<blockquote class="callout">') == 1
    assert re.search(r'<blockquote class="callout">\s*<p>🟦 explanation</p>', html)

    custom = bah.build_html(tmp_path, marker="NOTE:").html
    assert custom.count('<blockquote class="callout">') == 1
    assert re.search(r'<blockquote class="callout">\s*<p>NOTE: custom marker</p>', custom)


def test_adjacent_blockquotes_are_split_into_quote_and_callouts(tmp_path):
    """python-markdown merges adjacent blockquotes; annotations must still become callouts."""
    write(tmp_path / "r.md", "# t\n\n> 🟦 note A\n\n> original quote\n\n> 🟦 note B\n\npara\n")
    html = bah.build_html(tmp_path).html
    assert html.count('<blockquote class="callout">') == 2
    assert html.count("<blockquote>") == 1
    assert re.search(
        r'<blockquote class="callout">\s*<p>🟦 note A</p>\s*</blockquote>\s*'
        r"<blockquote>\s*<p>original quote</p>\s*</blockquote>\s*"
        r'<blockquote class="callout">\s*<p>🟦 note B</p>\s*</blockquote>\s*<p>para</p>',
        html,
    )


def test_groups_order_leftover_and_warning_for_missing_file(tmp_path):
    for name in ("a.md", "b.md", "c.md"):
        write(tmp_path / name, f"# {name}\n\ntext\n")
    write(tmp_path / "groups.json", '[["Second", ["c.md"]], ["First", ["a.md", "missing.md"]]]')
    result = bah.build_html(tmp_path, groups_file=tmp_path / "groups.json")
    headings = re.findall(r'<h2 id="(g-[^"]+)">([^<]+)</h2>', result.html)
    assert headings == [("g-second", "Second"), ("g-first", "First"), ("g-other", "Other")]
    assert result.reports == 3
    assert result.html.index('id="g-other"') < result.html.index("<summary>b.md</summary>")
    assert len(result.warnings) == 1
    assert "missing.md" in result.warnings[0]


def test_intro_uses_the_same_markdown_extensions(tmp_path):
    write(tmp_path / "r.md", "# t\n\ntext\n")
    write(
        tmp_path / "intro.md",
        "| a | b |\n|---|---|\n| 1 | 2 |\n\n```py\nx = 1\n```\n\n> 🟦 intro note\n",
    )
    html = bah.build_html(tmp_path, intro_md=tmp_path / "intro.md").html
    banner = html.split('<div class="banner">')[1].split("</div>")[0]
    assert "<table>" in banner
    assert "<pre><code" in banner
    assert 'class="callout"' in banner


def test_expand_opens_every_report(example_dir):
    html = bah.build_html(example_dir / "reports", expand=True).html
    assert html.count("<details") == 2
    assert html.count('class="report" open>') == 2
    assert 'class="report" open>' not in bah.build_html(example_dir / "reports").html


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["--annotated-dir", "nope"], "annotated dir is not a directory"),
        (
            ["--annotated-dir", "{reports}", "--figures-dir", "nope"],
            "figures dir is not a directory",
        ),
        (
            ["--annotated-dir", "{reports}", "--figures-captions", "{captions}"],
            "--figures-captions requires --figures-dir",
        ),
        (["--annotated-dir", "{reports}", "--intro-md", "nope.md"], "intro file not found"),
        (["--annotated-dir", "{reports}", "--groups", "nope.json"], "groups file not found"),
    ],
)
def test_missing_paths_fail_fast(example_dir, tmp_path, capsys, argv, message):
    values = {
        "reports": str(example_dir / "reports"),
        "captions": str(example_dir / "figures" / "captions.json"),
    }
    argv = [arg.format(**values) for arg in argv] + ["--out", str(tmp_path / "o.html")]
    with pytest.raises(SystemExit) as exc:
        bah.main(argv)
    assert exc.value.code == 2
    assert message in capsys.readouterr().err
    assert not (tmp_path / "o.html").exists()


def test_invalid_json_is_reported(tmp_path):
    write(tmp_path / "r.md", "# t\n\ntext\n")
    write(tmp_path / "groups.json", '{"not": "a list"}')
    with pytest.raises(bah.BuildError, match="groups file"):
        bah.build_html(tmp_path, groups_file=tmp_path / "groups.json")
    write(tmp_path / "captions.json", "not json")
    with pytest.raises(bah.BuildError, match="invalid JSON"):
        bah.build_html(tmp_path, figures_dir=tmp_path, captions_file=tmp_path / "captions.json")


def test_cli_writes_lf_file_and_prints_summary(example_dir, tmp_path, capsys):
    out = tmp_path / "nested" / "digest.html"
    argv = ["--annotated-dir", str(example_dir / "reports"), "--out", str(out), "--title", "Demo"]
    assert bah.main(argv) == 0
    data = out.read_bytes()
    assert data.startswith(b"<!doctype html>")
    assert b"\r\n" not in data
    assert "WROTE" in capsys.readouterr().out


def test_help_and_error_without_markdown_installed(example_dir, tmp_path):
    """``--help`` must not need python-markdown; a build without it must fail clearly."""

    def run(*cli_args: str) -> subprocess.CompletedProcess:
        code = (
            "import runpy, sys\n"
            "sys.modules['markdown'] = None\n"  # makes `import markdown` raise ImportError
            f"sys.argv = ['build_annotated_html.py', *{list(cli_args)!r}]\n"
            f"runpy.run_path({str(SCRIPT)!r}, run_name='__main__')\n"
        )
        env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
        return subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", env=env
        )

    helped = run("--help")
    assert helped.returncode == 0
    assert "usage:" in helped.stdout

    built = run("--annotated-dir", str(example_dir / "reports"), "--out", str(tmp_path / "o.html"))
    assert built.returncode == 1
    assert "missing dependency 'markdown'" in built.stderr
    assert not (tmp_path / "o.html").exists()
