"""Write per-run artifacts under eval-results/langgraph/<run-id>/.

Delegates the actual rendering + I/O to ``shared.output.writer`` so every
framework produces apples-to-apples report.md / report.json / run.json.
"""

from __future__ import annotations

from pathlib import Path
from uuid import UUID

from shared.output import write_run as _shared_write_run
from shared.schemas import ResearchReport, RunMetadata


def write_run(
    run_id: UUID,
    report: ResearchReport,
    run_meta: RunMetadata,
    critique: str | None = None,
) -> Path:
    return _shared_write_run("langgraph", run_id, report, run_meta, critique)
