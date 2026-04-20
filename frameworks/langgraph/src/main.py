"""LangGraph research workflow CLI.

Usage:
    python -m src.main "Compare recent multi-agent orchestration frameworks"
    python -m src.main --query "..." --url https://arxiv.org/abs/2401.00001
    python -m src.main eval-golden   # run all golden_queries.json entries
"""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import typer
from rich.console import Console

from shared.providers import load_provider_config
from shared.schemas import RunMetadata

from .graph import build_graph
from .infra import ensure_qdrant_collection, finish_run, start_run
from .llm import build_llm
from .output import write_run

app = typer.Typer(add_completion=False, help="LangGraph research workflow.")
console = Console()
log = logging.getLogger("agentic.langgraph")


def _langfuse_handler():
    """Best-effort Langfuse CallbackHandler. Returns [] on failure."""
    try:
        public = os.environ.get("LANGFUSE_PUBLIC_KEY")
        secret = os.environ.get("LANGFUSE_SECRET_KEY")
        host = os.environ.get("LANGFUSE_HOST", "http://langfuse:3000")
        if not public or not secret:
            log.info("Langfuse keys not set; skipping tracing.")
            return []
        from langfuse.callback import CallbackHandler  # type: ignore

        return [CallbackHandler(public_key=public, secret_key=secret, host=host)]
    except Exception as e:  # noqa: BLE001
        log.warning("Langfuse init failed: %s", e)
        return []


async def _run_one(query: str, urls: list[str]) -> Path:
    run_id = uuid4()
    started = datetime.utcnow()
    config = load_provider_config()

    start_run(run_id, "langgraph", query, config.provider, config.model)
    ensure_qdrant_collection()

    llm = build_llm(config)
    graph = build_graph(llm)

    initial_state = {
        "run_id": run_id,
        "started_at": started,
        "query": query,
        "ad_hoc_urls": urls,
        "errors": [],
    }

    callbacks = _langfuse_handler()
    runtime_config = {
        "configurable": {"thread_id": str(run_id)},
        "callbacks": callbacks,
    }

    final_state = await graph.ainvoke(initial_state, config=runtime_config)

    report = final_state.get("report")
    if not report:
        raise RuntimeError("writer produced no report; see errors in state")

    summarized = final_state.get("summarized") or []
    run_meta = RunMetadata(
        run_id=run_id,
        framework="langgraph",
        query=query,
        started_at=started,
        finished_at=None,
        provider=config.provider,
        model=config.model,
        source_count=len(summarized),
        report_path="",  # filled by write_run
    )
    report_path = write_run(run_id, report, run_meta, final_state.get("critique"))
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
    asyncio.run(_run_one(query, list(url)))


@app.command("eval-golden")
def eval_golden() -> None:
    """Run all queries in shared/datasets/golden_queries.json and score each."""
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

    async def _run_all():
        from shared.evals import judge_report

        for entry in data["queries"]:
            console.rule(f"[bold]{entry['id']}")
            path = await _run_one(entry["query"], [])
            # Re-load the produced report for scoring.
            report_json = (path.parent / "report.json").read_text(encoding="utf-8")
            from shared.schemas import ResearchReport

            report = ResearchReport.model_validate_json(report_json)
            score = await judge_report(report)
            (path.parent / "judge.json").write_text(
                score.model_dump_json(indent=2), encoding="utf-8"
            )
            console.print(f"[cyan]judge overall: {score.overall.score:.2f}[/cyan]")

    asyncio.run(_run_all())


if __name__ == "__main__":
    app()
