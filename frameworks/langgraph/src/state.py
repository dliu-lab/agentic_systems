"""LangGraph state — accumulates across nodes.

Using a TypedDict rather than a pydantic BaseModel so LangGraph's reducers
(``operator.add`` style) can merge list fields cleanly across parallel
branches. Where we need strict validation (e.g. final report), we lift into
pydantic schemas explicitly.
"""

from __future__ import annotations

import operator
from datetime import datetime
from typing import Annotated, TypedDict
from uuid import UUID

from shared.schemas import Paper, ResearchReport


class Subtopic(TypedDict):
    subtopic: str
    rationale: str
    search_keywords: list[str]


class ResearchState(TypedDict, total=False):
    run_id: UUID
    started_at: datetime
    query: str
    ad_hoc_urls: list[str]

    # Filled by source_intake
    ad_hoc_papers: list[Paper]

    # Filled by planner
    subtopics: list[Subtopic]

    # Filled by source_discovery / validation
    candidates: list[Paper]
    validated: list[Paper]

    # Filled by paper_selection
    selected: list[Paper]

    # Filled by summarizer
    summarized: list[Paper]

    # Filled by comparison
    comparison: str

    # Filled by writer
    report: ResearchReport

    # Filled by critic
    critique: str | None

    # Errors accumulated non-fatally. The reducer is `operator.add` so nodes
    # can return `{"errors": ["node: msg"]}` and the list concatenates across
    # the run instead of being overwritten by the last writer.
    errors: Annotated[list[str], operator.add]
