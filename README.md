# report-annotator

[![CI](https://github.com/HamsterPark/report-annotator/actions/workflows/ci.yml/badge.svg)](https://github.com/HamsterPark/report-annotator/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

A [Claude Code](https://docs.claude.com/en/docs/claude-code) **skill** that turns a folder of
jargon-heavy Markdown reports into **one self-contained HTML digest** where every paragraph and
table carries a plain-language explanation, and all charts are embedded with their own captions.

> **The core idea: don't summarize — annotate.**
> Summaries throw away content. This skill keeps every original byte and *inserts* an
> explanation block (`> 🟦 …`) after each paragraph/table/heading, then **verifies** that the
> original survived. The output is 100% of the original **plus** the explanations — so a
> newcomer can read a dense research log end-to-end without already knowing the metrics,
> acronyms, and config names.

![Annotated digest: table of contents, an embedded chart with its caption, and a report whose headings, paragraphs and tables are each followed by a blue explanation callout](docs/screenshot.png)

*A digest built from the example's first report (rendered with `--expand`): contents, the
embedded chart with its caption, and every heading, paragraph and table followed by a blue
explanation callout. Open [`example/sample_output.html`](example/sample_output.html) for the
full two-report version.*

## Why

Research logs, ablation tables, and experiment reports are full of shorthand (`c_miou`, `q_mae`,
`LoRA r8`, `CI#4`, `focal_ce`, …). Handing them to a teammate, an advisor, or your future self
usually means a painful decode pass. This skill automates that decode pass and bundles
everything — text, tables, charts — into a single portable file you can open in any browser.

## How it works

1. **Fan out** one annotation subagent per report, in batches of up to 10 running in parallel.
   Each agent preserves the original verbatim and inserts a `> 🟦 explanation` blockquote after
   every paragraph, table, and heading — decoding the jargon and stating what was actually
   done. It writes the annotated copy to an output folder.
2. **Verify.** [`scripts/check_verbatim.py`](scripts/check_verbatim.py) strips the
   explanations again and diffs the result against the originals. Any dropped or altered line
   fails the check, and the offending agent is re-run.
3. **(Optional) charts.** A small project-specific script renders PNGs into `figures/`, each
   with a one-paragraph caption (terms + how to read it + takeaway).
4. **Consolidate.** [`scripts/build_annotated_html.py`](scripts/build_annotated_html.py)
   renders all annotated reports and embeds the figures (base64) into one self-contained HTML
   with a table of contents and collapsible per-report sections.

See [`SKILL.md`](SKILL.md) for the full methodology, the annotation prompt template, and the
batching/chunking rules for large report sets.

## Install

The skill is just `SKILL.md` plus the `scripts/` folder. Python 3.10+ is required, and the
builder needs the `markdown` package.

```bash
# personal skill, available in every project (bash / Git Bash):
git clone https://github.com/HamsterPark/report-annotator.git && cd report-annotator
mkdir -p ~/.claude/skills/report-annotator && cp SKILL.md ~/.claude/skills/report-annotator/ && cp -r scripts ~/.claude/skills/report-annotator/
pip install markdown
```

```powershell
# same thing in PowerShell:
git clone https://github.com/HamsterPark/report-annotator.git; cd report-annotator
New-Item -ItemType Directory -Force "$HOME/.claude/skills/report-annotator" | Out-Null; Copy-Item SKILL.md, scripts -Destination "$HOME/.claude/skills/report-annotator" -Recurse -Force
pip install markdown
```

For a project-level skill use `<your-project>/.claude/skills/report-annotator/` as the target
instead of `~/.claude/skills/report-annotator/`.

Then ask Claude: *"用 report-annotator 把这些报告加注释整合成一个 HTML"* /
*"annotate every paragraph and chart of these reports into one HTML"* — or invoke it directly
with `/report-annotator path/to/reports English`.

## Use the builder directly

The scripts also work without Claude, on any folder of Markdown files. Install them as CLIs
with `pip install git+https://github.com/HamsterPark/report-annotator.git` (this gives you
`report-annotator-build` and `report-annotator-check`), or call the files directly:

```bash
pip install markdown
python scripts/build_annotated_html.py \
  --annotated-dir annotated/ \
  --figures-dir figures/ \                     # optional
  --figures-captions figures/captions.json \   # optional
  --intro-md intro.md \                        # optional banner
  --groups groups.json \                       # optional TOC grouping
  --title "My Project — Annotated Report" \
  --out REPORT_annotated.html
```

- Only blockquotes that start with the marker (default `🟦`, change with `--marker`) are styled
  as explanation callouts; other blockquotes keep a neutral style.
- `--expand` renders every report section open (useful for screenshots or print-to-PDF).
- Anchor ids are stable across builds, all inserted names are HTML-escaped, and a missing path
  or malformed JSON stops the build with a clear error instead of producing a broken file.
- `--help` and `--version` work even before `markdown` is installed.

## Verbatim check

```bash
python scripts/check_verbatim.py originals/ annotated/        # folders, matched by file name
python scripts/check_verbatim.py report.md annotated/report.md  # or a single pair
```

The checker removes every `> 🟦 …` blockquote from the annotated copy and diffs the remainder
against the original. It prints `OK <file> (<n> annotations)` per report or `FAIL <file>` with
a unified diff, warns about annotations that are not followed by a blank line (they would
render inside the callout) and about files with no annotations at all, and exits with status 1
if anything differs. Trailing whitespace and blank-line runs are ignored unless you pass
`--strict`.

## Example

[`example/`](example/) contains two sample reports in both forms — [`originals/`](example/originals)
and the [`reports/`](example/reports) that an annotation agent produced from them — plus a demo
chart and the committed [`sample_output.html`](example/sample_output.html) (open it in a
browser). Reproduce it from the repository root:

```bash
python scripts/check_verbatim.py example/originals example/reports
python scripts/build_annotated_html.py --annotated-dir example/reports \
  --figures-dir example/figures --figures-captions example/figures/captions.json \
  --title "Demo — Annotated Report" --out example/sample_output.html
```

The second command overwrites the committed `example/sample_output.html`; the build is
deterministic, so `git status` stays clean unless the builder itself changed (CI checks this).

## Limitations

- **Raw HTML passes through.** Markdown is rendered with [Python-Markdown](https://python-markdown.github.io/),
  which keeps any HTML in the source (including `<script>`) unchanged, and JSON captions are
  inserted as HTML on purpose. Build only from sources you trust, and do not publish the result
  if the reports contain anything private.
- **The check guards the text, not the explanations.** `check_verbatim.py` proves nothing was
  dropped or altered; whether an explanation is *correct* is still up to the agent and your
  review.
- **One explanation is one blockquote paragraph.** Python-Markdown merges adjacent blockquotes;
  the builder splits annotation paragraphs out again, but a multi-paragraph annotation loses
  the callout style after its first paragraph.
- **Python-Markdown is not CommonMark.** A list needs a blank line before it, and other small
  dialect differences apply to the source reports.
- **Flat input folder.** Only `*.md` files directly inside `--annotated-dir` are bundled.
- **File size.** Base64 embedding inflates images by about a third; a digest of 50 reports with
  a dozen charts is a few megabytes, which browsers handle fine.

## Development

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
ruff check . && ruff format --check .
pytest
```

CI runs the same lint and tests on Python 3.10–3.13 (Linux) and 3.13 (Windows), rebuilds the
example digest and compares it byte-for-byte with the committed one, and runs the verbatim
check on the example. Regenerate `example/figures/` with `python example/make_demo_figure.py`
(needs matplotlib) and `example/sample_output.html` with the command in the Example section
whenever the builder's output changes. Release notes live in [`CHANGELOG.md`](CHANGELOG.md).

## Origin

Distilled from a real run that annotated **53 ML research reports** (1,597 inline explanations +
9 chart captions) into a single 1.7 MB HTML using **53 parallel agents** — every paragraph and
every chart explained in the reader's language. This repo generalizes that workflow so it works
for any folder of Markdown reports.

## License

MIT — see [LICENSE](LICENSE).
