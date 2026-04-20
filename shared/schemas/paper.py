"""Paper metadata schema — the shared contract between tool modules and agents.

Every `shared/tools/<source>.py` module returns ``Paper`` (or a list of them).
Every framework's summarizer/comparison/writer agents consume ``Paper`` objects
with the same fields. Cross-framework comparison is only meaningful if this
shape is stable.

Field set mirrors the metadata list in README.md §Research Sources.
"""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class SourceAccessMode(str, Enum):
    """How the paper record was obtained — affects trust and follow-up.

    ``api`` — retrieved via an official metadata endpoint (highest trust).
    ``canonical_id`` — resolved via DOI/arXiv ID/Semantic Scholar ID.
    ``pdf`` — parsed from a direct PDF URL.
    ``html_metadata`` — extracted from HTML meta tags / JSON-LD.
    ``manual_reference`` — URL stored but content not fetched (blocked/gated).
    """

    api = "api"
    canonical_id = "canonical_id"
    pdf = "pdf"
    html_metadata = "html_metadata"
    manual_reference = "manual_reference"


SourcePlatform = Literal[
    "arxiv",
    "semantic_scholar",
    "doaj",
    "hal",
    "paperswithcode",
    "mdpi",
    "crossref",
    "openai_research",
    "google_scholar",
    "researchgate",
    "citeseerx",
    "arxiv_sanity",
    "user_provided",
    "unknown",
]


class Paper(BaseModel):
    """A single research artefact — paper, repo, dataset, or documentation page."""

    model_config = ConfigDict(extra="forbid")

    title: str
    authors: list[str] = Field(default_factory=list)
    publication_date: date | None = None
    source_platform: SourcePlatform
    url: HttpUrl
    user_provided_url: HttpUrl | None = None
    canonical_url: HttpUrl | None = None
    abstract: str | None = None
    citation_information: str | None = None
    pdf_url: HttpUrl | None = None
    code_url: HttpUrl | None = None
    dataset_url: HttpUrl | None = None
    summary: str | None = None
    relevance_score: float | None = Field(default=None, ge=0.0, le=1.0)
    access_mode: SourceAccessMode = SourceAccessMode.api

    # Canonical identifiers — any that are known. Used for deduplication.
    arxiv_id: str | None = None
    doi: str | None = None
    semantic_scholar_id: str | None = None
    openalex_id: str | None = None
    pubmed_id: str | None = None


class PaperList(BaseModel):
    """Convenience wrapper so tool modules return a structured list rather than
    a bare Python list (easier for frameworks with strict structured-output APIs).
    """

    model_config = ConfigDict(extra="forbid")

    query: str
    papers: list[Paper]
