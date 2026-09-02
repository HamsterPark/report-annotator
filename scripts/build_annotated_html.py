#!/usr/bin/env python
"""Consolidate a folder of (annotated) Markdown reports plus optional figures into ONE
self-contained HTML digest.

Part of the ``report-annotator`` skill. The annotation itself (inserting ``> 🟦 explanation``
blockquotes after every paragraph, table and heading) is done upstream by parallel subagents;
this script only renders and bundles. The output is a single portable HTML file: figures are
base64-embedded, CSS is inline and nothing is fetched from the network.

Requires ``pip install markdown`` to build (``--help`` and ``--version`` work without it).

Usage::

    python build_annotated_html.py \\
        --annotated-dir annotated/ \\
        --out REPORT.html \\
        --title "My Project — Annotated Report" \\
        [--figures-dir figures/] \\
        [--figures-captions figures/captions.json] \\
        [--intro-md intro.md] \\
        [--groups groups.json] \\
        [--marker 🟦] \\
        [--expand]

``groups.json`` (optional) groups the table of contents; reports not listed end up under
"Other"::

    [["Group title", ["a.md", "b.md"]], ["Other", ["c.md"]]]

``captions.json`` (optional) maps image file names to HTML captions::

    {"chart1.png": "<b>Explanation</b>: ...", ...}

Alternatively place a sidecar ``<name>.caption.md`` (Markdown) or ``<name>.caption.txt``
(plain text, escaped) next to each image.

Only blockquote paragraphs that start with the marker (default ``🟦``) are styled as
explanation callouts; other blockquotes keep a neutral style. Keep each explanation to one
blockquote paragraph, separated from its neighbours by blank lines.

Security note: Markdown is rendered with raw HTML pass-through (standard Markdown behaviour)
and JSON captions are inserted as HTML on purpose. Build only from sources you trust, and do
not publish the result if the reports contain anything private.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

__version__ = "0.1.0"

DEFAULT_MARKER = "🟦"
MD_EXTENSIONS = ("tables", "fenced_code", "sane_lists")
IMG_EXT = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
}

CSS = """
body{font-family:-apple-system,Segoe UI,Roboto,'Microsoft YaHei','PingFang SC',sans-serif;
max-width:1100px;margin:0 auto;padding:24px;color:#1a1a1a;line-height:1.6}
h1{border-bottom:3px solid #2c7fb8;padding-bottom:8px}
h2{margin-top:34px;border-bottom:2px solid #ccc;padding-bottom:5px;color:#2c7fb8}
.toc{background:#f6f8fa;border:1px solid #ddd;border-radius:8px;padding:14px 14px 14px 30px;
font-size:14px}
.toc ul{margin:4px 0}
table{border-collapse:collapse;margin:10px 0;font-size:13px}
th,td{border:1px solid #ccc;padding:5px 9px;text-align:left}
th{background:#eef3f8}tr:nth-child(even){background:#fafafa}
code{background:#f0f0f0;padding:1px 4px;border-radius:3px;font-size:12px}
pre{background:#1e1e1e;color:#e8e8e8;padding:12px;border-radius:6px;overflow-x:auto;font-size:12px}
pre code{background:none;color:inherit}
.chart{margin:18px 0;padding:14px;border:1px solid #e0e0e0;border-radius:8px;background:#fff}
.chart img{max-width:100%;height:auto;display:block;margin:0 auto}
.cnbox{margin-top:10px;background:#eef6ff;border-left:4px solid #2c7fb8;padding:10px 14px;
font-size:13.5px;border-radius:4px}
details.report{margin:8px 0;border:1px solid #ddd;border-radius:6px;background:#fff}
details.report>summary{cursor:pointer;padding:9px 12px;font-weight:600;background:#f6f8fa;
font-family:monospace;font-size:13px}
details.report[open]>summary{border-bottom:1px solid #ddd}
.md{padding:6px 18px}
.md blockquote{margin:6px 0;padding:4px 14px;border-left:4px solid #ccc;color:#555}
.md blockquote.callout{background:#eef6ff;border-left:4px solid #2c7fb8;padding:6px 14px;
color:#234;border-radius:4px}
.banner{background:#fff8e1;border:1px solid #ffe082;border-radius:6px;padding:12px 16px;
font-size:14px}
.meta{color:#666;font-size:13px}
"""


class BuildError(Exception):
    """Invalid input: a missing path, malformed JSON or an empty report folder."""


# --------------------------------------------------------------------------- markdown


def _markdown_module():
    """Import python-markdown lazily so ``--help``/``--version`` work without it installed."""
    try:
        import markdown
    except ImportError:  # pragma: no cover - exercised through a subprocess in the tests
        sys.exit("error: missing dependency 'markdown' -- install it with: pip install markdown")
    return markdown


def _leading_text(element) -> str:
    """First non-blank text inside *element* in document order (the element itself included)."""
    for node in element.iter():
        text = (node.text or "").strip()
        if text:
            return text
    return ""


def _callout_extension(marker: str):
    """Build a python-markdown extension that turns annotation blockquotes into callouts.

    A blockquote paragraph whose text starts with *marker* is an annotation. python-markdown
    merges adjacent blockquotes (``> quote`` + blank line + ``> 🟦 note`` become ONE
    ``<blockquote>``), so merged quotes are split again: every annotation paragraph becomes
    its own ``<blockquote class="callout">`` and the original quote keeps the neutral style.
    """
    from xml.etree import ElementTree as etree

    from markdown.extensions import Extension
    from markdown.treeprocessors import Treeprocessor

    def is_annotation(element) -> bool:
        return _leading_text(element).startswith(marker)

    def split_quote(parent, index, quote) -> None:
        children = list(quote)
        flags = [is_annotation(child) for child in children]
        if not any(flags):
            return
        if len(children) == 1:  # the common case: one annotation paragraph
            quote.set("class", "callout")
            return
        segments: list[tuple[bool, list]] = []
        for child, flagged in zip(children, flags, strict=True):
            if flagged:
                segments.append((True, [child]))
            elif segments and not segments[-1][0]:
                segments[-1][1].append(child)
            else:
                segments.append((False, [child]))
        parent.remove(quote)
        for offset, (callout, members) in enumerate(segments):
            piece = etree.Element("blockquote")
            if callout:
                piece.set("class", "callout")
            piece.text = quote.text
            piece.extend(members)
            piece.tail = quote.tail if offset == len(segments) - 1 else "\n"
            parent.insert(index + offset, piece)

    class CalloutTreeprocessor(Treeprocessor):
        def run(self, root):
            for parent in list(root.iter()):
                # Walk backwards so that replacing a child with several does not shift indexes.
                for index in range(len(parent) - 1, -1, -1):
                    if parent[index].tag == "blockquote":
                        split_quote(parent, index, parent[index])

    class CalloutExtension(Extension):
        def extendMarkdown(self, md):
            # Priority 25 runs before the inline processor (20), i.e. on the raw source text,
            # so a marker containing Markdown syntax (e.g. "**NOTE**") still matches.
            md.treeprocessors.register(CalloutTreeprocessor(md), "report_annotator_callout", 25)

    return CalloutExtension()


def render_markdown(text: str, marker: str = DEFAULT_MARKER) -> str:
    """Render Markdown to HTML; blockquotes starting with *marker* get ``class="callout"``."""
    markdown = _markdown_module()
    return markdown.markdown(text, extensions=[*MD_EXTENSIONS, _callout_extension(marker)])


# --------------------------------------------------------------------------- helpers


def slugify(text: str) -> str:
    """ASCII slug for anchors; input with no ASCII letters falls back to a short stable hash."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^A-Za-z0-9]+", "-", ascii_text).strip("-").lower()
    return slug or hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]


class IdFactory:
    """Deterministic, unique HTML ids: the same inputs produce the same ids on every build."""

    def __init__(self) -> None:
        self._used: set[str] = set()

    def make(self, prefix: str, text: str) -> str:
        base = f"{prefix}-{slugify(text)}"
        candidate, n = base, 1
        while candidate in self._used:
            n += 1
            candidate = f"{base}-{n}"
        self._used.add(candidate)
        return candidate


def data_uri(path: Path) -> str:
    """Base64 ``data:`` URI for an image file."""
    mime = IMG_EXT.get(path.suffix.lower(), "application/octet-stream")
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


def caption_for(image: Path, captions: dict[str, str], marker: str = DEFAULT_MARKER) -> str:
    """HTML caption for *image*: ``captions.json`` wins, then ``<name>.caption.md`` / ``.txt``."""
    if image.name in captions:
        return captions[image.name]  # HTML by design, see the module docstring
    for ext, is_markdown in ((".caption.md", True), (".caption.txt", False)):
        sidecar = image.with_name(image.stem + ext)
        if sidecar.is_file():
            text = sidecar.read_text(encoding="utf-8")
            return render_markdown(text, marker) if is_markdown else html.escape(text)
    return ""


def _count(n: int, noun: str) -> str:
    """``1 report`` / ``2 reports``."""
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def _read_json(path: Path, what: str):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BuildError(f"{what} {path}: invalid JSON ({exc})") from exc


def load_groups(path: Path) -> list[tuple[str, list[str]]]:
    """Read ``groups.json``: ``[["Group title", ["a.md", ...]], ...]``."""
    data = _read_json(path, "groups file")
    valid = isinstance(data, list) and all(
        isinstance(group, list)
        and len(group) == 2
        and isinstance(group[0], str)
        and isinstance(group[1], list)
        and all(isinstance(name, str) for name in group[1])
        for group in data
    )
    if not valid:
        raise BuildError(f'groups file {path}: expected [["Group title", ["a.md", ...]], ...]')
    return [(title, list(files)) for title, files in data]


def load_captions(path: Path) -> dict[str, str]:
    """Read ``captions.json``: ``{"image.png": "<html caption>", ...}``."""
    data = _read_json(path, "captions file")
    valid = isinstance(data, dict) and all(
        isinstance(key, str) and isinstance(value, str) for key, value in data.items()
    )
    if not valid:
        raise BuildError(f'captions file {path}: expected {{"image.png": "<html caption>", ...}}')
    return data


def _require(path: Path | None, what: str, *, directory: bool) -> None:
    if path is None:
        return
    if directory and not path.is_dir():
        raise BuildError(f"{what} is not a directory: {path}")
    if not directory and not path.is_file():
        raise BuildError(f"{what} not found: {path}")


# --------------------------------------------------------------------------- build


@dataclass
class BuildResult:
    html: str
    reports: int
    figures: int
    warnings: list[str] = field(default_factory=list)


def build_html(
    annotated_dir: str | Path,
    *,
    title: str = "Annotated Report",
    figures_dir: str | Path | None = None,
    captions_file: str | Path | None = None,
    intro_md: str | Path | None = None,
    groups_file: str | Path | None = None,
    marker: str = DEFAULT_MARKER,
    expand: bool = False,
) -> BuildResult:
    """Render every ``*.md`` in *annotated_dir* (plus optional figures) into one HTML page.

    Raises :class:`BuildError` for missing paths, malformed JSON or an empty folder. Non-fatal
    problems (a group listing an unknown file, a caption without an image, ...) are returned
    in ``BuildResult.warnings``.
    """
    annotated_dir = Path(annotated_dir)
    figures_dir = Path(figures_dir) if figures_dir else None
    captions_file = Path(captions_file) if captions_file else None
    intro_md = Path(intro_md) if intro_md else None
    groups_file = Path(groups_file) if groups_file else None

    _require(annotated_dir, "annotated dir", directory=True)
    _require(figures_dir, "figures dir", directory=True)
    _require(captions_file, "captions file", directory=False)
    _require(intro_md, "intro file", directory=False)
    _require(groups_file, "groups file", directory=False)
    if captions_file and not figures_dir:
        raise BuildError("--figures-captions requires --figures-dir")

    warnings: list[str] = []
    md_files = sorted(p.name for p in annotated_dir.glob("*.md") if p.is_file())
    if not md_files:
        raise BuildError(f"no .md files in {annotated_dir}")

    # Grouping of the table of contents.
    if groups_file:
        groups = load_groups(groups_file)
        for group_title, files in groups:
            for name in files:
                if name not in md_files:
                    warnings.append(
                        f"groups file lists '{name}' (group '{group_title}') "
                        f"but it is not in {annotated_dir}; skipped"
                    )
        listed = {name for _, files in groups for name in files}
        leftover = [name for name in md_files if name not in listed]
        if leftover:
            groups.append(("Other", leftover))
    else:
        groups = [("Reports", md_files)]

    # Figures, embedded as base64 data URIs.
    charts: list[tuple[str, str, str]] = []
    if figures_dir:
        captions = load_captions(captions_file) if captions_file else {}
        images = sorted(p for p in figures_dir.iterdir() if p.suffix.lower() in IMG_EXT)
        if not images:
            warnings.append(f"no images found in {figures_dir}")
        image_names = {p.name for p in images}
        for key in captions:
            if key not in image_names:
                warnings.append(f"caption for '{key}' has no matching image in {figures_dir}")
        for image in images:
            charts.append((image.stem, data_uri(image), caption_for(image, captions, marker)))

    # Table of contents and report sections.
    ids = IdFactory()
    open_attr = " open" if expand else ""
    toc = ['<ul class="toc">']
    if charts:
        toc.append('<li><a href="#charts">📊 Figures</a></li>')
    sections: list[str] = []
    n_reports = 0
    for group_title, files in groups:
        entries, links = [], []
        for name in files:
            if name not in md_files:
                continue
            path = annotated_dir / name
            rid = ids.make("r", path.stem)
            label = html.escape(name)
            body = render_markdown(path.read_text(encoding="utf-8"), marker)
            entries.append(
                f'<details id="{rid}" class="report"{open_attr}><summary>{label}</summary>'
                f'<div class="md">{body}</div></details>'
            )
            links.append(f'<li><a href="#{rid}">{label}</a></li>')
            n_reports += 1
        if entries:
            gid = ids.make("g", group_title)
            group_label = html.escape(group_title)
            toc.append(
                f'<li><a href="#{gid}"><b>{group_label}</b></a><ul>{"".join(links)}</ul></li>'
            )
            sections.append(f'<h2 id="{gid}">{group_label}</h2>' + "".join(entries))
    toc.append("</ul>")

    charts_html: list[str] = []
    if charts:
        charts_html.append('<h2 id="charts">📊 Figures</h2>')
        for name, src, caption in charts:
            caption_html = f'<div class="cnbox">{caption}</div>' if caption else ""
            label = html.escape(name)
            charts_html.append(
                f'<div class="chart"><h3>{label}</h3>'
                f'<img src="{src}" alt="{label}"/>{caption_html}</div>'
            )

    intro_html = ""
    if intro_md:
        intro_body = render_markdown(intro_md.read_text(encoding="utf-8"), marker)
        intro_html = f'<div class="banner">{intro_body}</div>'

    safe_title = html.escape(title)
    reports_label = _count(n_reports, "report")
    figures_label = _count(len(charts), "figure")
    page = f"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{safe_title}</title><style>{CSS}</style></head><body>
<h1>{safe_title}</h1>
<p class="meta">{reports_label} · {figures_label} · self-contained single-file HTML ·
generated by the <code>report-annotator</code> skill.</p>
{intro_html}
<h2>Contents</h2>
{"".join(toc)}
{"".join(charts_html)}
{"".join(sections)}
<hr><p class="meta">{_count(n_reports, "annotated report")} · {figures_label} · self-contained</p>
</body></html>
"""
    return BuildResult(html=page, reports=n_reports, figures=len(charts), warnings=warnings)


# --------------------------------------------------------------------------- cli


def _configure_streams() -> None:
    """Never crash on a console that cannot print emoji/CJK (e.g. a cp936 Windows console)."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Bundle annotated Markdown reports (+ figures) into one self-contained HTML.",
        epilog=(
            'groups.json:   [["Group title", ["a.md", "b.md"]], ...]   '
            '(unlisted reports go under "Other")\n'
            'captions.json: {"chart.png": "<html caption>", ...}   '
            "(or a <name>.caption.md/.txt sidecar next to each image)"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--annotated-dir", required=True, type=Path, help="folder of annotated *.md reports"
    )
    parser.add_argument("--out", required=True, type=Path, help="output HTML file")
    parser.add_argument(
        "--title", default="Annotated Report", help="page title (default: %(default)s)"
    )
    parser.add_argument(
        "--figures-dir", type=Path, help="folder of PNG/JPG/GIF/WEBP/SVG figures to embed"
    )
    parser.add_argument(
        "--figures-captions", type=Path, help="captions JSON; requires --figures-dir"
    )
    parser.add_argument(
        "--intro-md", type=Path, help="Markdown rendered as a banner above the contents"
    )
    parser.add_argument("--groups", type=Path, help="groups JSON to organise the table of contents")
    parser.add_argument(
        "--marker",
        default=DEFAULT_MARKER,
        help="prefix identifying explanation blockquotes (default: %(default)s)",
    )
    parser.add_argument("--expand", action="store_true", help="render report sections expanded")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_streams()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = build_html(
            args.annotated_dir,
            title=args.title,
            figures_dir=args.figures_dir,
            captions_file=args.figures_captions,
            intro_md=args.intro_md,
            groups_file=args.groups,
            marker=args.marker,
            expand=args.expand,
        )
    except BuildError as exc:
        parser.error(str(exc))  # prints usage + message, exits with status 2
    for warning in result.warnings:
        print(f"warning: {warning}", file=sys.stderr)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(result.html, encoding="utf-8", newline="\n")
    size_kb = len(result.html.encode("utf-8")) / 1024
    counts = f"{_count(result.reports, 'report')}, {_count(result.figures, 'figure')}"
    print(f"WROTE {args.out}  ({size_kb:.0f} KB, {counts})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
