"""The ``report_annotator`` package.

This is the ``scripts/`` folder of the Claude Code skill, exposed as an importable package by
``pyproject.toml`` so the console scripts (``report-annotator-build``, ``report-annotator-check``)
and the test-suite can use it. The modules stay standalone (no imports between them) so the
folder can be copied verbatim into ``~/.claude/skills/report-annotator/``.
"""

__version__ = "0.1.0"
