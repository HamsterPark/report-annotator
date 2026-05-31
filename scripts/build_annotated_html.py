#!/usr/bin/env python
"""Consolidate a folder of (annotated) Markdown reports + optional figures into ONE
self-contained HTML digest.

Part of the `report-annotator` skill. The annotation (inserting "> 🟦 explanation" blocks
after every paragraph/table) is done upstream by parallel subagents; this script just renders
+ bundles. Output is a single portable HTML (figures base64-embedded, CSS inline, no network).

Requires: pip install markdown

Usage:
    python build_annotated_html.py \
        --annotated-dir annotated/ \
        --out REPORT.html \
        --title "My Project — Annotated Report" \
        [--figures-dir figures/] \
        [--figures-captions figures/captions.json] \
        [--intro-md intro.md] \
        [--groups groups.json] \
        [--marker 🟦]

groups.json (optional): [["Group title", ["a.md", "b.md"]], ["Other", ["c.md"]]]
captions.json (optional): {"chart1.png": "<html caption>", ...}
  (or place a sidecar `<name>.caption.md` / `<name>.caption.txt` next to each image)
"""
import argparse
import base64
import json
import sys
from pathlib import Path

try:
    import markdown as md
except ImportError:
    sys.exit("missing dependency: pip install markdown")

IMG_EXT = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
           ".gif": "image/gif", ".webp": "image/webp", ".svg": "image/svg+xml"}

CSS = """
body{font-family:-apple-system,Segoe UI,Roboto,'Microsoft YaHei','PingFang SC',sans-serif;
max-width:1100px;margin:0 auto;padding:24px;color:#1a1a1a;line-height:1.6}
h1{border-bottom:3px solid #2c7fb8;padding-bottom:8px}
h2{margin-top:34px;border-bottom:2px solid #ccc;padding-bottom:5px;color:#2c7fb8}
.toc{background:#f6f8fa;border:1px solid #ddd;border-radius:8px;padding:14px 14px 14px 30px;font-size:14px}
.toc ul{margin:4px 0}
table{border-collapse:collapse;margin:10px 0;font-size:13px}
th,td{border:1px solid #ccc;padding:5px 9px;text-align:left}
th{background:#eef3f8}tr:nth-child(even){background:#fafafa}
code{background:#f0f0f0;padding:1px 4px;border-radius:3px;font-size:12px}
pre{background:#1e1e1e;color:#e8e8e8;padding:12px;border-radius:6px;overflow-x:auto;font-size:12px}
pre code{background:none;color:inherit}
.chart{margin:18px 0;padding:14px;border:1px solid #e0e0e0;border-radius:8px;background:#fff}
.chart img{max-width:100%;height:auto;display:block;margin:0 auto}
.cnbox{margin-top:10px;background:#eef6ff;border-left:4px solid #2c7fb8;padding:10px 14px;font-size:13.5px;border-radius:4px}
details.report{margin:8px 0;border:1px solid #ddd;border-radius:6px;background:#fff}
details.report>summary{cursor:pointer;padding:9px 12px;font-weight:600;background:#f6f8fa;font-family:monospace;font-size:13px}
details.report[open]>summary{border-bottom:1px solid #ddd}
.md{padding:6px 18px}
.md blockquote{background:#eef6ff;border-left:4px solid #2c7fb8;margin:6px 0;padding:6px 14px;color:#234;border-radius:4px}
.banner{background:#fff8e1;border:1px solid #ffe082;border-radius:6px;padding:12px 16px;font-size:14px}
.meta{color:#666;font-size:13px}
"""


def render_md(path):
    return md.markdown(Path(path).read_text(encoding="utf-8"),
                       extensions=["tables", "fenced_code", "sane_lists"])


def b64_img(path):
    mime = IMG_EXT.get(path.suffix.lower(), "application/octet-stream")
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{data}"


def caption_for(img_path, captions):
    if img_path.name in captions:
        return captions[img_path.name]
    for ext in (".caption.md", ".caption.txt"):
        side = img_path.with_suffix("")  # drop .png
        side = side.with_name(side.name + ext)
        if side.exists():
            txt = side.read_text(encoding="utf-8")
            return md.markdown(txt) if ext.endswith(".md") else txt
    return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--annotated-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="Annotated Report")
    ap.add_argument("--figures-dir")
    ap.add_argument("--figures-captions")
    ap.add_argument("--intro-md")
    ap.add_argument("--groups")
    ap.add_argument("--marker", default="🟦")
    args = ap.parse_args()

    adir = Path(args.annotated_dir)
    md_files = sorted(p.name for p in adir.glob("*.md"))
    if not md_files:
        sys.exit(f"no .md files in {adir}")

    # grouping
    if args.groups:
        groups = json.loads(Path(args.groups).read_text(encoding="utf-8"))
        used = {f for _, fl in groups for f in fl}
        leftover = [f for f in md_files if f not in used]
        if leftover:
            groups.append(["Other", leftover])
    else:
        groups = [["Reports", md_files]]

    # charts
    charts = []
    if args.figures_dir:
        fdir = Path(args.figures_dir)
        captions = {}
        if args.figures_captions and Path(args.figures_captions).exists():
            captions = json.loads(Path(args.figures_captions).read_text(encoding="utf-8"))
        for img in sorted(fdir.iterdir()):
            if img.suffix.lower() in IMG_EXT:
                charts.append((img.stem, b64_img(img), caption_for(img, captions)))

    # assemble
    toc = ['<ul class="toc">']
    if charts:
        toc.append('<li><a href="#charts">📊 Figures</a></li>')
    sections, n = [], 0
    for gname, flist in groups:
        secs, links = [], []
        for fn in flist:
            p = adir / fn
            if not p.exists():
                continue
            rid = fn.replace(".", "_")
            secs.append(f'<details id="{rid}" class="report"><summary>{fn}</summary>'
                        f'<div class="md">{render_md(p)}</div></details>')
            links.append(f'<li><a href="#{rid}">{fn}</a></li>')
            n += 1
        if secs:
            gid = "g_" + str(abs(hash(gname)) % 100000)
            toc.append(f'<li><a href="#{gid}"><b>{gname}</b></a><ul>{"".join(links)}</ul></li>')
            sections.append(f'<h2 id="{gid}">{gname}</h2>' + "".join(secs))
    toc.append("</ul>")

    charts_html = []
    if charts:
        charts_html.append('<h2 id="charts">📊 Figures</h2>')
        for name, src, cap in charts:
            cap_html = f'<div class="cnbox">{cap}</div>' if cap else ""
            charts_html.append(f'<div class="chart"><h3>{name}</h3>'
                               f'<img src="{src}" alt="{name}"/>{cap_html}</div>')

    intro = ""
    if args.intro_md and Path(args.intro_md).exists():
        intro = f'<div class="banner">{md.markdown(Path(args.intro_md).read_text(encoding="utf-8"), extensions=["tables"])}</div>'

    html = f"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{args.title}</title><style>{CSS}</style></head><body>
<h1>{args.title}</h1>
<p class="meta">{n} reports · {len(charts)} figures · self-contained single-file HTML ·
generated by the <code>report-annotator</code> skill.</p>
{intro}
<h2>Contents</h2>
{''.join(toc)}
{''.join(charts_html)}
{''.join(sections)}
<hr><p class="meta">{n} annotated reports · {len(charts)} figures · self-contained</p>
</body></html>"""

    out = Path(args.out)
    out.write_text(html, encoding="utf-8")
    print(f"WROTE {out}  ({len(html)/1024:.0f} KB, {n} reports, {len(charts)} figures)")


if __name__ == "__main__":
    main()
