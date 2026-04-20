"""Shared output rendering & file writer.

Every framework writes the same three artifacts per run under
``eval-results/<framework>/<run-id>/``:

    report.md    — human-readable rendering of ResearchReport
    report.json  — denormalized ResearchReport for cross-run diffing
    run.json     — RunMetadata (provider, model, timings, source count)

Keeping this in ``shared/`` ensures reports are apples-to-apples across
frameworks — the comparison is about orchestration, not rendering.
"""

from .renderer import render_markdown
from .writer import write_run

__all__ = ["render_markdown", "write_run"]
