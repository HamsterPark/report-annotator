"""Packaging sanity checks."""

from __future__ import annotations

import re

import report_annotator
from report_annotator import build_annotated_html, check_verbatim


def test_versions_are_in_sync(root_dir):
    pyproject = (root_dir / "pyproject.toml").read_text(encoding="utf-8")
    declared = re.search(r'^version = "([^"]+)"$', pyproject, re.MULTILINE).group(1)
    assert build_annotated_html.__version__ == declared
    assert check_verbatim.__version__ == declared
    assert report_annotator.__version__ == declared


def test_skill_frontmatter_is_valid(root_dir):
    """Claude Code requires `name`/`description`; keep the description under 1024 chars."""
    text = (root_dir / "SKILL.md").read_text(encoding="utf-8")
    assert text.startswith("---\n")
    frontmatter = text.split("---\n")[1]
    assert re.search(r"^name: report-annotator$", frontmatter, re.MULTILINE)
    description = re.search(r"^description: >-\n((?:  .*\n)+)", frontmatter, re.MULTILINE)
    assert description
    assert len(" ".join(line.strip() for line in description.group(1).splitlines())) <= 1024
