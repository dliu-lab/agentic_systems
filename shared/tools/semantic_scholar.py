"""Semantic Scholar Graph API search.

Docs: https://api.semanticscholar.org/api-docs/graph
API key is optional but raises rate limits; set SEMANTIC_SCHOLAR_API_KEY.
"""

from __future__ import annotations

import os
from datetime import date

from shared.schemas import Paper, PaperList, SourceAccessMode

from ._cache import cached
from ._http import client
from ._rate_limit import limit

_API = "https://api.semanticscholar.org/graph/v1/paper/search"
_FIELDS = ",".join(
    [
        "paperId",
        "externalIds",
        "title",
        "abstract",
        "year",
        "publicationDate",
        "authors.name",
        "url",
        "openAccessPdf",
        "citationCount",
        "venue",
    ]
)


async def _fetch(query: str, limit_: int) -> dict:
    headers: dict[str, str] = {}
    api_key = os.environ.get("SEMANTIC_SCHOLAR_API_KEY")
    if api_key:
        headers["x-api-key"] = api_key
    async with client() as c:
        r = await c.get(
            _API,
            params={"query": query, "limit": limit_, "fields": _FIELDS},
            headers=headers,
        )
        r.raise_for_status()
        return r.json()


def _parse(payload: dict) -> list[Paper]:
    out: list[Paper] = []
    for item in payload.get("data", []):
        ext = item.get("externalIds") or {}
        pub_date: date | None = None
        if (iso := item.get("publicationDate")):
            try:
                pub_date = date.fromisoformat(iso)
            except ValueError:
                pub_date = None
        elif (year := item.get("year")):
            try:
                pub_date = date(int(year), 1, 1)
            except (TypeError, ValueError):
                pub_date = None

        pdf = (item.get("openAccessPdf") or {}).get("url")

        out.append(
            Paper(
                title=item.get("title") or "",
                authors=[a.get("name") or "" for a in item.get("authors") or []],
                publication_date=pub_date,
                source_platform="semantic_scholar",
                url=item.get("url") or f"https://www.semanticscholar.org/paper/{item['paperId']}",  # type: ignore[arg-type]
                canonical_url=item.get("url"),  # type: ignore[arg-type]
                abstract=item.get("abstract"),
                pdf_url=pdf,  # type: ignore[arg-type]
                arxiv_id=ext.get("ArXiv"),
                doi=ext.get("DOI"),
                semantic_scholar_id=item.get("paperId"),
                pubmed_id=ext.get("PubMed"),
                access_mode=SourceAccessMode.api,
            )
        )
    return out


async def search(query: str, *, limit_: int = 20) -> PaperList:
    params = {"query": query, "limit": limit_}
    payload: dict = await cached(
        "semantic_scholar",
        params,
        lambda: limit("semantic_scholar", lambda: _fetch(query, limit_)),
    )
    return PaperList(query=query, papers=_parse(payload))
