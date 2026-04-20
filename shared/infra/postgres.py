"""Postgres writes for the research_runs ledger.

Every write is defensive — a flaky DB must not kill a research run.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime
from uuid import UUID

import psycopg

log = logging.getLogger(__name__)


def _conn() -> psycopg.Connection:
    return psycopg.connect(
        os.environ.get(
            "DATABASE_URL",
            "postgresql://agentic:agentic_lab_dev@postgres:5432/agentic",
        )
    )


def start_run(
    run_id: UUID,
    framework: str,
    query: str,
    provider: str,
    model: str,
) -> None:
    """Insert a `running` row in research_runs. No-op on DB failure."""
    try:
        with _conn() as conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO research_runs "
                "(run_id, framework, query, started_at, status, provider, model) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (str(run_id), framework, query, datetime.utcnow(), "running", provider, model),
            )
    except Exception as e:  # noqa: BLE001
        log.warning("start_run failed: %s", e)


def finish_run(
    run_id: UUID,
    status: str,
    langfuse_trace: str | None,
    report_path: str,
) -> None:
    """Update finished_at/status/report_path. No-op on DB failure."""
    try:
        with _conn() as conn, conn.cursor() as cur:
            cur.execute(
                "UPDATE research_runs SET "
                "finished_at = %s, status = %s, langfuse_trace = %s, report_path = %s "
                "WHERE run_id = %s",
                (datetime.utcnow(), status, langfuse_trace, report_path, str(run_id)),
            )
    except Exception as e:  # noqa: BLE001
        log.warning("finish_run failed: %s", e)
