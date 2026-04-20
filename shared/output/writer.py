"""File writer for report artifacts under eval-results/<framework>/<run-id>/."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from uuid import UUID

from shared.schemas import ResearchReport, RunMetadata

from .renderer import render_markdown


def _eval_root(framework: str) -> Path:
    """Return the output root for a given framework, preferring the mounted
    Docker path then falling back to the repo-relative path for bare-metal dev.
    """
    candidates = [
        Path(f"/workspace/eval-results/{framework}"),
        Path(__file__).resolve().parents[2] / "eval-results" / framework,
    ]
    for c in candidates:
        try:
            c.mkdir(parents=True, exist_ok=True)
            return c
        except OSError:
            continue
    raise RuntimeError(f"cannot locate eval-results/{framework} directory")


def write_run(
    framework: str,
    run_id: UUID,
    report: ResearchReport,
    run_meta: RunMetadata,
    critique: str | None = None,
) -> Path:
    out_dir = _eval_root(framework) / str(run_id)
    out_dir.mkdir(parents=True, exist_ok=True)

    report_path = out_dir / "report.md"
    report_path.write_text(render_markdown(report, critique), encoding="utf-8")

    run_meta_with_path = run_meta.model_copy(
        update={"report_path": str(report_path), "finished_at": datetime.utcnow()}
    )
    (out_dir / "run.json").write_text(
        run_meta_with_path.model_dump_json(indent=2), encoding="utf-8"
    )

    (out_dir / "report.json").write_text(
        json.dumps(report.model_dump(mode="json"), indent=2, default=str),
        encoding="utf-8",
    )
    return report_path
