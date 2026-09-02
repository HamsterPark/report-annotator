# Example

A tiny, self-contained demo of the `report-annotator` workflow and output format.

- `originals/` — two short research reports as they were written (the input of Step 1).
- `reports/` — the same reports **already annotated**: each heading/paragraph/table is followed
  by a `> 🟦 Explanation` block. This is what the per-report annotation agents produce.
- `make_demo_figure.py` — Step 3 example: renders `figures/demo_rank_ablation.png` and writes
  `figures/captions.json`. Needs matplotlib.
- `sample_output.html` — the bundled result (Step 4), committed so you can open it directly.

Reproduce from the repository root (`pip install markdown` first):

```bash
# Step 2: prove that the annotated copies still contain the originals verbatim
python scripts/check_verbatim.py example/originals example/reports

# Step 3 (optional, needs matplotlib): regenerate the demo chart + caption
python example/make_demo_figure.py

# Step 4: bundle everything into one HTML (overwrites the committed sample_output.html)
python scripts/build_annotated_html.py \
  --annotated-dir example/reports \
  --figures-dir example/figures \
  --figures-captions example/figures/captions.json \
  --title "Demo — Annotated Report" \
  --out example/sample_output.html
```

The build is deterministic, so rebuilding leaves `git status` clean unless the builder changed.
Add `--expand` to render every report section open (the README screenshot was made that way).
Open `sample_output.html` in any browser — one portable file, charts embedded, every block
explained.
