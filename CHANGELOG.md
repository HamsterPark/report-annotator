# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-09-02

First tagged release of the skill and its tooling.

### Added

- `scripts/check_verbatim.py`: strips the annotation blockquotes from an annotated report and
  diffs the result against the original (file or folder mode); exits 1 with a unified diff on
  any difference and warns about annotations not followed by a blank line.
- `pyproject.toml` with the `report-annotator-build` / `report-annotator-check` console
  scripts, a ruff configuration and a `dev` extra.
- pytest suite (29 tests) and a GitHub Actions workflow running ruff and pytest on Python
  3.10–3.13 (Linux) and 3.13 (Windows), rebuilding the example digest and comparing it with the
  committed one.
- Builder flags `--expand` (render every report section open) and `--version`; plain-text
  caption sidecars are HTML-escaped.
- `example/originals/` (un-annotated versions of the sample reports), a README screenshot and
  this changelog.
- SKILL.md: skill-directory paths, batching (at most 10 agents per batch), chunking of huge
  reports, the mandatory verbatim check step and a raw-HTML security note.

### Fixed

- Anchor ids were derived from `hash()` and changed on every build; they are now slugs of the
  file/group names, stable across runs and unique.
- Titles, file names, group names and figure names are HTML-escaped.
- `--marker` had no effect and every blockquote was styled as an explanation; only blockquote
  paragraphs starting with the marker become callouts, and adjacent blockquotes merged by
  python-markdown are split again.
- `--intro-md` is rendered with the same Markdown extensions as the reports.
- A missing `--figures-dir` crashed with a traceback while missing `--figures-captions`,
  `--intro-md` or `--groups` paths were silently ignored; all now stop the build with a clear
  error, and groups listing unknown files produce a warning.
- `--help` no longer requires python-markdown to be installed.
- The output file is written with LF line endings on every platform.
- Report and figure counts in the page and the console summary are pluralised correctly.

[0.1.0]: https://github.com/HamsterPark/report-annotator/releases/tag/v0.1.0
