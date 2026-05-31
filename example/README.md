# Example

A tiny, self-contained demo of the `report-annotator` output format.

- `reports/` — two **already-annotated** Markdown reports (each paragraph/table has a
  `> 🟦 Explanation` block). This is what the per-report annotation agents produce in Step 1.
- `make_demo_figure.py` — Step 2 example: renders `figures/demo_rank_ablation.png` +
  `figures/captions.json`.
- `sample_output.html` — the bundled result (Step 3), committed so you can open it directly.

Reproduce:

```bash
pip install markdown matplotlib
python make_demo_figure.py
python ../scripts/build_annotated_html.py \
  --annotated-dir reports \
  --figures-dir figures \
  --figures-captions figures/captions.json \
  --title "Demo — Annotated Report" \
  --out sample_output.html
```

Open `sample_output.html` in any browser — one portable file, charts embedded, every block
explained.
