# report-annotator

A [Claude Code](https://docs.claude.com/en/docs/claude-code) **skill** that turns a folder of
jargon-heavy Markdown reports into **one self-contained HTML digest** where every paragraph and
table carries a plain-language explanation, and all charts are embedded with their own captions.

> **The core idea: don't summarize — annotate.**
> Summaries throw away content. This skill keeps every original byte and *inserts* an
> explanation block (`> 🟦 …`) after each paragraph/table/heading. The output is 100% of the
> original **plus** the explanations — so a newcomer can read a dense research log end-to-end
> without already knowing the metrics, acronyms, and config names.

## Why

Research logs, ablation tables, and experiment reports are full of shorthand (`c_miou`, `q_mae`,
`LoRA r8`, `CI#4`, `focal_ce`, …). Handing them to a teammate, an advisor, or your future self
usually means a painful decode pass. This skill automates that decode pass and bundles
everything — text, tables, charts — into a single portable file you can open in any browser.

## How it works

1. **Fan out** one annotation subagent per report (in parallel). Each agent preserves the
   original verbatim and inserts a `> 🟦 explanation` blockquote after every paragraph, table,
   and heading — decoding the jargon and stating what was actually done. It writes the annotated
   copy to an output folder.
2. **(Optional) charts.** A small project-specific script renders PNGs into `figures/`, each with
   a one-paragraph caption (terms + how to read it + takeaway).
3. **Consolidate.** [`scripts/build_annotated_html.py`](scripts/build_annotated_html.py) renders
   all annotated reports + embeds the figures (base64) into one self-contained HTML with a table
   of contents and collapsible per-report sections.

See [`SKILL.md`](SKILL.md) for the full methodology and the annotation prompt template.

## Install (as a Claude Code skill)

```bash
# personal skill (available in every project):
mkdir -p ~/.claude/skills/report-annotator
cp SKILL.md ~/.claude/skills/report-annotator/
cp -r scripts ~/.claude/skills/report-annotator/

# or project skill:
cp -r . <your-project>/.claude/skills/report-annotator/
```

Then just ask Claude: *"用 report-annotator 把这些报告加注释整合成一个 HTML"* /
*"annotate every paragraph and chart of these reports into one HTML"*.

## Use the builder directly

```bash
pip install markdown
python scripts/build_annotated_html.py \
  --annotated-dir annotated/ \
  --figures-dir figures/ \                     # optional
  --figures-captions figures/captions.json \   # optional
  --intro-md intro.md \                        # optional banner
  --title "My Project — Annotated Report" \
  --out REPORT_annotated.html
```

## Example

[`example/`](example/) contains two already-annotated sample reports and the command that
bundles them — run it to see the output format:

```bash
python scripts/build_annotated_html.py --annotated-dir example/reports \
  --figures-captions example/figures/captions.json --figures-dir example/figures \
  --title "Demo — Annotated Report" --out example/sample_output.html
```

## Origin

Distilled from a real run that annotated **53 ML research reports** (1,597 inline explanations +
9 chart captions) into a single 1.7 MB HTML using **53 parallel agents** — every paragraph and
every chart explained in the reader's language. This repo generalizes that workflow so it works
for any folder of Markdown reports.

## License

MIT — see [LICENSE](LICENSE).
