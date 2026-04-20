"""Research report schema — the structured output every framework produces."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from .paper import Paper


class ReportSection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    heading: str
    body_markdown: str
    cited_paper_ids: list[str] = Field(default_factory=list)  # arxiv_id / doi / ss_id


class ResearchReport(BaseModel):
    """Top-level structured output of a research run.

    Frameworks must return this (or convert to it) before writing report.md
    and run.json. The shape is aligned with the LLM-as-judge rubric in
    ``shared/evals/judge.py``.
    """

    model_config = ConfigDict(extra="forbid")

    query: str
    executive_summary: str
    sections: list[ReportSection]
    compared_findings: str
    open_questions: list[str] = Field(default_factory=list)
    sources: list[Paper]
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
