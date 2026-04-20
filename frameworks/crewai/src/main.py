"""CrewAI research workflow CLI.

Usage:
    python -m src.main run "Compare recent multi-agent orchestration frameworks"
    python -m src.main run "..." --url https://arxiv.org/abs/2401.00001
    python -m src.main eval-golden   # run all golden_queries.json entries
"""

from __future__ import annotations

import logging
import os
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import typer
from rich.console import Console

from shared.infra import ensure_qdrant_collection, finish_run, start_run
from shared.output import write_run
from shared.providers import load_provider_config
from shared.schemas import RunMetadata

from .flow import ResearchFlow
from .llm import build_llm

app = typer.Typer(add_completion=False, help="CrewAI research workflow.")
console = Console()
log = logging.getLogger("agentic.crewai")


def _configure_litellm_callbacks() -> None:
    """Best-effort Langfuse tracing via LiteLLM's callback hook. No-ops on
    missing keys or import failures — the run still produces its report."""
    public = os.environ.get("LANGFUSE_PUBLIC_KEY")
    secret = os.environ.get("LANGFUSE_SECRET_KEY")
    if not public or not secret:
        log.info("Langfuse keys not set; skipping tracing.")
        return
    try:
        import litellm  # type: ignore

        litellm.success_callback = ["langfuse"]
        litellm.failure_callback = ["langfuse"]
    except Exception as e:  # noqa: BLE001
        log.warning("litellm+langfuse init failed: %s", e)


def _run_one(query: str, urls: list[str]) -> Path:
    run_id = uuid4()
    started = datetime.utcnow()
    config = load_provider_config()

    start_run(run_id, "crewai", query, config.provider, config.model)
    ensure_qdrant_collection()
    _configure_litellm_callbacks()

    llm = build_llm(config)
    flow = ResearchFlow(llm=llm)
    flow.kickoff(
        inputs={
            "run_id": str(run_id),  # pydantic coerces back to UUID
            "started_at": started,
            "query": query,
            "ad_hoc_urls": urls,
        }
    )

    report = flow.state.report
    if not report:
        raise RuntimeError("writer produced no report; see run.json errors")

    run_meta = RunMetadata(
        run_id=run_id,
        framework="crewai",
        query=query,
        started_at=started,
        finished_at=None,
        provider=config.provider,
        model=config.model,
        source_count=len(flow.state.summarized),
        report_path="",
    )
    report_path = write_run("crewai", run_id, report, run_meta, flow.state.critique)
    finish_run(run_id, status="completed", langfuse_trace=None, report_path=str(report_path))
    console.print(f"[green]✓ Report written:[/green] {report_path}")
    return report_path


@app.command()
def run(
    query: str = typer.Argument(..., help="Research query"),
    url: list[str] = typer.Option([], "--url", "-u", help="Optional ad-hoc source URL(s)"),
) -> None:
    """Run the research workflow for a single query."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    _run_one(query, list(url))


@app.command("eval-golden")
def eval_golden() -> None:
    """Run all queries in shared/datasets/golden_queries.json and score each."""
    import asyncio
    import json as _json

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    candidates = [
        Path("/workspace/shared/datasets/golden_queries.json"),
        Path(__file__).resolve().parents[3] / "shared" / "datasets" / "golden_queries.json",
    ]
    queries_path = next((p for p in candidates if p.exists()), None)
    if not queries_path:
        raise typer.Exit("golden_queries.json not found")
    data = _json.loads(queries_path.read_text(encoding="utf-8"))

    async def _judge_all():
        from shared.evals import judge_report
        from shared.schemas import ResearchReport

        for entry in data["queries"]:
            console.rule(f"[bold]{entry['id']}")
            path = _run_one(entry["query"], [])
            report_json = (path.parent / "report.json").read_text(encoding="utf-8")
            report = ResearchReport.model_validate_json(report_json)
            score = await judge_report(report)
            (path.parent / "judge.json").write_text(
                score.model_dump_json(indent=2), encoding="utf-8"
            )
            console.print(f"[cyan]judge overall: {score.overall.score:.2f}[/cyan]")

    asyncio.run(_judge_all())


if __name__ == "__main__":
    app()
