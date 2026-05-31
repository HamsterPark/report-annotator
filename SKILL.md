---
name: report-annotator
description: >-
  Annotate a folder of Markdown reports with plain-language explanations inserted after
  every paragraph, table, and heading (fanned out across parallel subagents — one per
  report), then consolidate everything into a single self-contained, chart-embedded HTML
  digest. Use when the user asks to "explain/annotate these reports", "add a glossary inline",
  "make a reader-friendly version", or "combine all reports into one HTML with charts".
---

# Report Annotator

Turn a pile of jargon-heavy Markdown reports into **one self-contained HTML** where every
paragraph and table carries a plain-language explanation, and all charts are embedded with
their own captions. Designed for research logs, ablation tables, experiment reports — anything
where a non-expert reader needs the terms decoded and "what was actually done" spelled out.

The trick that makes it good: **don't summarize — annotate.** Summaries lose content. This
skill preserves every original byte and *inserts* an explanation block after each piece, so the
result is 100% of the original plus the explanations.

## When to use

- "为每一段、每一张图表加中文解释" / "explain every paragraph and chart"
- "把所有报告整合成一个 HTML / combine all reports into one HTML report"
- "add an inline glossary so a newcomer can read this"
- A folder of `.md` reports that share jargon (metrics, acronyms, config names).

## How it works (3 steps)

### Step 1 — Fan out one annotation agent per report

List the report files. For **each** report, spawn a subagent (use the most capable model you
can; run them **in parallel** — many in one message, or via a Workflow). Give each agent this
template (fill `<PATH>`, `<OUTPATH>`, `<LANG>`, and a project-specific glossary):

```
You are annotating a technical report for a reader who may not know the jargon.
1. Read the file at <PATH>.
2. Produce an annotated copy: preserve ALL original content EXACTLY — every heading,
   paragraph, table, code block, and list, verbatim and in order.
   After EACH paragraph, table, and section heading, INSERT one blockquote line:
       > 🟦 **<LANG> explanation**: ...
   The explanation must (a) decode every technical term / metric / acronym / symbol in that
   block in plain <LANG>, and (b) state concretely what was done and what the numbers mean.
3. Every paragraph and every table MUST get an explanation. Do NOT remove or alter any
   original text. Keep code identifiers in their original form.
4. Write the annotated Markdown to <OUTPATH> with the Write tool.
   Reply with one line confirming the file + how many explanations you added.
Project glossary (decode these when seen): <e.g. metric names, model variants, config keys>
```

Notes:
- **Parallelism**: one agent per report is the natural unit. Tiny/near-identical reports can
  share an agent; huge reports still go to one agent (it reads + writes the whole file).
- **Agents write to disk** (`<annotated_dir>/<same_name>.md`) so you don't pass big text back.
- Pick `🟦` (or any marker) consistently — the HTML builder styles blockquotes as callouts.
- Use the user's language for `<LANG>` (e.g. 中文).

### Step 2 — (Optional) make charts

If the reports have numeric data worth plotting, write a small project-specific matplotlib
script that saves PNGs into a `figures/` dir. For each figure, also provide a one-paragraph
explanation (terms + how to read it + the takeaway) — either a `figures/<name>.caption.md`
sidecar or a `figures/captions.json` mapping `{ "<name>.png": "<html caption>" }`.
The builder embeds each PNG as base64 with its caption below it. (Charts are optional —
skip this step if there's nothing to plot.)

### Step 3 — Consolidate into one HTML

Run the bundled builder (needs `pip install markdown`):

```
python scripts/build_annotated_html.py \
  --annotated-dir <annotated_dir> \
  --figures-dir figures \                # optional
  --figures-captions figures/captions.json \  # optional
  --intro-md intro.md \                  # optional exec-summary banner
  --title "My Project — Annotated Report" \
  --out REPORT_annotated.html
```

It produces a **single self-contained HTML**: a table of contents, every report as a
collapsible section (full annotated text, tables rendered, `🟦` blocks styled as blue
callouts), and all figures embedded inline as base64 with captions. No external files, no
network — opens in any browser.

## Tips / gotchas

- **Verbatim is the contract.** If an agent paraphrases instead of preserving + inserting,
  re-run it; the value is original + explanation, not a rewrite.
- **Self-contained output.** Images are base64-embedded so the HTML is one portable file.
- **Markdown tables** need the `tables` extension (the builder enables it) — most research
  reports are table-heavy.
- **Group the TOC** by topic via an optional `groups.json` (`[["Group name", ["a.md","b.md"]]]`);
  otherwise reports are listed alphabetically.
- **Don't leak secrets.** If you publish the HTML, make sure the source reports contain nothing
  private.

## Origin

Distilled from a real run that annotated 53 ML research reports (1,597 inline explanations +
9 chart captions) into one 1.7 MB HTML using 53 parallel agents. See the repo README.
