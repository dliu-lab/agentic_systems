"""Run metadata schema — the structure of run.json next to report.md."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AgentStep(BaseModel):
    """One node execution in the workflow graph (framework-agnostic shape)."""

    model_config = ConfigDict(extra="forbid")

    name: str
    started_at: datetime
    finished_at: datetime | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    latency_ms: int | None = None
    notes: str | None = None


class RunMetadata(BaseModel):
    """Written to eval-results/<framework>/<run-id>/run.json.

    Langfuse holds the full per-call trace; this file is the
    git-trackable diff-friendly summary.
    """

    model_config = ConfigDict(extra="forbid")

    run_id: UUID
    framework: str
    query: str
    started_at: datetime
    finished_at: datetime | None = None
    provider: str
    model: str
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_latency_ms: int = 0
    estimated_cost_usd: float | None = None
    langfuse_trace_url: str | None = None
    steps: list[AgentStep] = Field(default_factory=list)
    source_count: int = 0
    report_path: str
