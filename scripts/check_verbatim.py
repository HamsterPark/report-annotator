#!/usr/bin/env python
"""Verify that annotated Markdown reports preserve their originals verbatim.

The ``report-annotator`` contract is "annotate, don't summarize": an annotation agent may only
*insert* explanation blockquotes (``> 🟦 ...``); every original byte must survive. This script
strips those blockquotes from an annotated copy and diffs the result against the original.

Usage::

    python check_verbatim.py ORIGINAL ANNOTATED [--marker 🟦] [--strict] [--quiet]

``ORIGINAL`` and ``ANNOTATED`` are either two files or two folders (matched by file name).

An annotation is a blockquote whose first line, right after ``>``, starts with the marker;
all following ``>`` lines belong to it. Other blockquotes are treated as original content.
By default trailing whitespace and runs of blank lines are ignored (annotations are usually
surrounded by blank lines); ``--strict`` compares byte for byte after stripping.

Exit status: 0 when everything matches, 1 when differences were found, 2 on usage errors.
No third-party dependencies.
"""

from __future__ import annotations

import argparse
import difflib
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

__version__ = "0.1.0"

DEFAULT_MARKER = "🟦"
_QUOTE_LINE = re.compile(r"^ {0,3}>\s?(.*)$")


def strip_annotations(text: str, marker: str = DEFAULT_MARKER) -> tuple[str, int, list[str]]:
    """Remove annotation blockquotes from *text*.

    Returns ``(stripped_text, annotation_count, warnings)``. A warning is produced when a
    non-blank line directly follows an annotation, because Markdown would render that line as
    part of the callout (a "lazy continuation") instead of as original text.
    """
    lines = text.splitlines()
    kept: list[str] = []
    warnings: list[str] = []
    count = 0
    i = 0
    while i < len(lines):
        match = _QUOTE_LINE.match(lines[i])
        if match and match.group(1).lstrip().startswith(marker):
            count += 1
            start = i
            i += 1
            while i < len(lines) and _QUOTE_LINE.match(lines[i]):
                i += 1
            if i < len(lines) and lines[i].strip():
                warnings.append(
                    f"line {i + 1}: no blank line after the annotation starting at line "
                    f"{start + 1}; it will render inside the callout"
                )
            continue
        kept.append(lines[i])
        i += 1
    stripped = "\n".join(kept)
    if text.endswith("\n"):
        stripped += "\n"
    return stripped, count, warnings


def normalize(text: str) -> list[str]:
    """Lines of *text* with trailing whitespace removed and blank-line runs collapsed."""
    result: list[str] = []
    previous_blank = True  # drops leading blank lines
    for line in text.splitlines():
        line = line.rstrip()
        if line:
            result.append(line)
            previous_blank = False
        elif not previous_blank:
            result.append("")
            previous_blank = True
    while result and result[-1] == "":
        result.pop()
    return result


@dataclass
class CheckResult:
    name: str
    ok: bool
    annotations: int = 0
    diff: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def check_pair(
    original: Path, annotated: Path, *, marker: str = DEFAULT_MARKER, strict: bool = False
) -> CheckResult:
    """Compare one original/annotated file pair."""
    name = annotated.name
    if not annotated.is_file():
        return CheckResult(name, False, warnings=[f"annotated copy missing: {annotated}"])
    original_text = original.read_text(encoding="utf-8")
    stripped, count, warnings = strip_annotations(annotated.read_text(encoding="utf-8"), marker)
    if count == 0:
        warnings.append(f"no annotations found (marker {marker!r}); wrong marker?")
    if strict:
        left, right = original_text.splitlines(), stripped.splitlines()
    else:
        left, right = normalize(original_text), normalize(stripped)
    diff = list(
        difflib.unified_diff(
            left,
            right,
            fromfile=f"original/{original.name}",
            tofile=f"annotated/{name} (annotations stripped)",
            lineterm="",
        )
    )
    return CheckResult(name, ok=not diff, annotations=count, diff=diff, warnings=warnings)


def collect_pairs(original: Path, annotated: Path) -> tuple[list[tuple[Path, Path]], list[str]]:
    """Resolve two paths (files or folders) into ``(original, annotated)`` pairs."""
    if original.is_file():
        if annotated.is_dir():
            annotated = annotated / original.name
        return [(original, annotated)], []
    if not original.is_dir():
        raise FileNotFoundError(f"original not found: {original}")
    if not annotated.is_dir():
        raise FileNotFoundError(f"annotated folder not found: {annotated}")
    originals = sorted(p for p in original.glob("*.md") if p.is_file())
    if not originals:
        raise FileNotFoundError(f"no .md files in {original}")
    pairs = [(p, annotated / p.name) for p in originals]
    known = {p.name for p in originals}
    extra = sorted(p.name for p in annotated.glob("*.md") if p.name not in known)
    warnings = [f"annotated file without an original, not checked: {name}" for name in extra]
    return pairs, warnings


def _configure_streams() -> None:
    """Never crash on a console that cannot print emoji/CJK (e.g. a cp936 Windows console)."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Check that annotated Markdown reports preserve the original text verbatim."
    )
    parser.add_argument("original", type=Path, help="original file, or folder of original *.md")
    parser.add_argument("annotated", type=Path, help="annotated file, or folder of annotated *.md")
    parser.add_argument(
        "--marker",
        default=DEFAULT_MARKER,
        help="prefix identifying explanation blockquotes (default: %(default)s)",
    )
    parser.add_argument(
        "--strict", action="store_true", help="also compare whitespace and blank lines"
    )
    parser.add_argument("--quiet", action="store_true", help="print only failures and the summary")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_streams()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        pairs, warnings = collect_pairs(args.original, args.annotated)
    except FileNotFoundError as exc:
        parser.error(str(exc))
    for warning in warnings:
        print(f"warning: {warning}", file=sys.stderr)

    failures = 0
    for original, annotated in pairs:
        result = check_pair(original, annotated, marker=args.marker, strict=args.strict)
        for warning in result.warnings:
            print(f"warning: {result.name}: {warning}", file=sys.stderr)
        if result.ok:
            if not args.quiet:
                print(f"OK    {result.name}  ({result.annotations} annotations)")
        else:
            failures += 1
            print(f"FAIL  {result.name}")
            for line in result.diff:
                print("      " + line)
    print(f"{len(pairs)} file(s) checked, {failures} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
