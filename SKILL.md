---
name: report-annotator
description: >-
  Annotate a folder of Markdown reports with plain-language explanations inserted after
  every paragraph, table, and heading (fanned out across parallel subagents — one per
  report), verify that nothing was lost, then consolidate everything into a single
  self-contained, chart-embedded HTML digest. Use when the user asks to "explain/annotate
  these reports", "add a glossary inline", "make a reader-friendly version", or "combine
  all reports into one HTML with charts".
argument-hint: "[reports-dir] [language]"
---

# Report Annotator

Turn a pile of jargon-heavy Markdown reports into **one self-contained HTML** where every
paragraph and table carries a plain-language explanation, and all charts are embedded with
their own captions. Designed for research logs, ablation tables, experiment reports — anything
where a non-expert reader needs the terms decoded and "what was actually done" spelled out.

The trick that makes it good: **don't summarize — annotate.** Summaries lose content. This
skill preserves every original byte and *inserts* an explanation block after each piece, so the
result is 100% of the original plus the explanations — and Step 2 checks that mechanically.

## When to use

- "为每一段、每一张图表加中文解释" / "explain every paragraph and chart"
- "把所有报告整合成一个 HTML / combine all reports into one HTML report"
- "add an inline glossary so a newcomer can read this"
- A folder of `.md` reports that share jargon (metrics, acronyms, config names).

## Inputs and where the scripts live

- **Reports folder** (`<reports_dir>`): the first argument if the skill was invoked with
  `$ARGUMENTS`; otherwise ask, or use the folder the user is talking about.
- **Language** (`<LANG>`): the second argument, else the language the user writes in.
- **Glossary**: skim two or three reports first and collect recurring metric names, model
  variants and config keys; every agent gets the same list.
- **Skill directory** (`<skill-dir>`): the folder that contains this `SKILL.md`, normally
  `~/.claude/skills/report-annotator/` or `<project>/.claude/skills/report-annotator/`.
  The scripts are at `<skill-dir>/scripts/`. Locate it first (e.g. `ls ~/.claude/skills`)
  and use **absolute paths** in every command below — the working directory is the user's
  project, not the skill folder.
- The builder needs `pip install markdown`; the verbatim checker has no dependencies.

## How it works (4 steps)

### Step 1 — Fan out one annotation agent per report

List the report files. For **each** report, spawn a subagent (use the most capable model you
can; run them **in parallel**). Give each agent this template (fill `<PATH>`, `<OUTPATH>`,
`<LANG>`, and the project glossary):

```
You are annotating a technical report for a reader who may not know the jargon.
1. Read the file at <PATH>.
2. Produce an annotated copy: preserve ALL original content EXACTLY — every heading,
   paragraph, table, code block, and list, verbatim and in order.
   After EACH paragraph, table, and section heading, INSERT one blockquote paragraph:
       > 🟦 **<LANG> explanation**: ...
   Put a blank line before and after it, and nothing else inside the blockquote.
   The explanation must (a) decode every technical term / metric / acronym / symbol in that
   block in plain <LANG>, and (b) state concretely what was done and what the numbers mean.
3. Every paragraph and every table MUST get an explanation. Do NOT remove or alter any
   original text. Keep code identifiers in their original form.
4. Write the annotated Markdown to <OUTPATH> with the Write tool.
   Reply with one line confirming the file + how many explanations you added.
Project glossary (decode these when seen): <e.g. metric names, model variants, config keys>
```

Rules of thumb:
- **Batching**: launch at most **10 agents per batch** (one message with up to 10 Agent
  calls), wait for the batch to finish, then launch the next. 53 reports = 6 batches. More
  than that at once tends to hit rate limits and makes failures hard to track.
- **One agent per report** is the natural unit. Tiny, near-identical reports can share an
  agent.
- **Huge reports** (more than ~1,500 lines or ~60 KB) exceed what one agent can write back
  reliably. Split them at top-level headings into `<name>.part1.md`, `<name>.part2.md`, …,
  give each part its own agent, then concatenate the annotated parts in order into
  `<annotated_dir>/<name>.md` before Step 2.
- **Agents write to disk** (`<annotated_dir>/<same_name>.md`) so big text never flows back
  through your context. Keep the original file names: Step 2 matches originals and annotated
  copies by name.
- **Marker**: keep `🟦` (or pick one marker and use it everywhere). Only blockquote paragraphs
  that *start* with the marker are styled as callouts; if you change it, pass the same
  `--marker` to both scripts in Steps 2 and 4.

### Step 2 — Verify that nothing was lost (mandatory)

```
python <skill-dir>/scripts/check_verbatim.py <reports_dir> <annotated_dir>
```

The checker strips every annotation blockquote and diffs the remainder against the original.
It prints `OK <file> (<n> annotations)` per report, or `FAIL <file>` with a unified diff, and
exits 1 if anything differs. Re-run the agent for every failing report (quote the diff in its
prompt: "you changed/dropped these lines — keep them verbatim") until the run ends with
`0 failed`. Also act on the warnings: *no blank line after an annotation* (the next paragraph
would render inside the callout) and *no annotations found* (wrong marker or an agent that
only summarized).

### Step 3 — (Optional) make charts

If the reports have numeric data worth plotting, write a small project-specific matplotlib
script that saves PNGs into a `figures/` dir. For each figure, also provide a one-paragraph
explanation (terms + how to read it + the takeaway) — either a `figures/<name>.caption.md`
sidecar or a `figures/captions.json` mapping `{ "<name>.png": "<html caption>" }`.
The builder embeds each PNG as base64 with its caption below it. Skip this step if there is
nothing to plot.

### Step 4 — Consolidate into one HTML

```
python <skill-dir>/scripts/build_annotated_html.py \
  --annotated-dir <annotated_dir> \
  --figures-dir figures \                      # optional
  --figures-captions figures/captions.json \   # optional
  --intro-md intro.md \                        # optional exec-summary banner
  --groups groups.json \                       # optional TOC grouping
  --title "My Project — Annotated Report" \
  --out REPORT_annotated.html
```

It produces a **single self-contained HTML**: a table of contents, every report as a
collapsible section (full annotated text, tables rendered, `🟦` blocks styled as blue
callouts, original quotes in a neutral style), and all figures embedded inline as base64 with
captions. No external files, no network — it opens in any browser. Add `--expand` to render
every section open (handy for a screenshot or a print-to-PDF). Missing paths or malformed JSON
stop the build with a clear error; warnings are printed for groups that list unknown files.

Finish by telling the user the output path, the number of reports and explanations (sum of the
Step 2 counts) and any warnings you could not resolve.

## Tips / gotchas

- **Verbatim is the contract.** If an agent paraphrases instead of preserving + inserting,
  Step 2 catches it; re-run that agent — the value is original + explanation, not a rewrite.
- **One explanation = one blockquote paragraph.** python-markdown merges adjacent
  blockquotes; the builder splits annotation paragraphs out again, but a multi-paragraph
  annotation would lose its callout style after the first paragraph.
- **Raw HTML passes through.** Markdown rendering keeps any HTML in the reports (including
  `<script>`) unchanged, and JSON captions are inserted as HTML on purpose. Only build from
  sources you trust.
- **Self-contained output.** Images are base64-embedded so the HTML is one portable file.
- **Markdown tables** need the `tables` extension (the builder enables it) — most research
  reports are table-heavy.
- **Group the TOC** by topic via an optional `groups.json` (`[["Group name", ["a.md","b.md"]]]`);
  unlisted reports land under "Other", otherwise everything is listed alphabetically.
- **Don't leak secrets.** If you publish the HTML, make sure the source reports contain nothing
  private.

## Origin

Distilled from a real run that annotated 53 ML research reports (1,597 inline explanations +
9 chart captions) into one 1.7 MB HTML using 53 parallel agents. See the repo README.
