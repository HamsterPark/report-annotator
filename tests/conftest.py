"""Shared fixtures.

The scripts are normally importable as ``report_annotator`` after ``pip install -e .``; for a
bare checkout the package is loaded straight from ``scripts/`` so ``pytest`` still works.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"

try:
    import report_annotator  # noqa: F401
except ImportError:  # pragma: no cover - only hit without an editable install
    spec = importlib.util.spec_from_file_location(
        "report_annotator", SCRIPTS / "__init__.py", submodule_search_locations=[str(SCRIPTS)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["report_annotator"] = module
    spec.loader.exec_module(module)


@pytest.fixture
def example_dir() -> Path:
    return ROOT / "example"


@pytest.fixture
def root_dir() -> Path:
    return ROOT
