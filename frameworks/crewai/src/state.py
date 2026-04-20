"""Flow state for CrewAI's `Flow` primitive.

CrewAI's Flow wants a pydantic BaseModel (or plain dict) as state. We pick
pydantic so type errors surface early instead of at the LLM boundary.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from shared.schemas import Paper, ResearchReport


class Subtopic(BaseModel):
    subtopic: str
    rationale: str = ""
    search_keywords: list[str] = Field(default_factory=list)


class ResearchState(BaseModel):
    """Shared blackboard between Flow steps and the nested Crews."""

    run_id: UUID = Field(default_factory=uuid4)
    started_at: datetime = Field(default_factory=datetime.utcnow)
    query: str = ""
    ad_hoc_urls: list[str] = Field(default_factory=list)

    # Populated by intake step
    ad_hoc_papers: list[Paper] = Field(default_factory=list)

    # Populated by planner crew
    subtopics: list[Subtopic] = Field(default_factory=list)

    # Populated by discovery / validation steps
    candidates: list[Paper] = Field(default_factory=list)
    validated: list[Paper] = Field(default_factory=list)

    # Populated by analysis crew
    selected: list[Paper] = Field(default_factory=list)
    summarized: list[Paper] = Field(default_factory=list)
    comparison: str = ""
    report: ResearchReport | None = None
    critique: str | None = None

    errors: list[str] = Field(default_factory=list)
