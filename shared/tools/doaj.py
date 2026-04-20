"""DOAJ (Directory of Open Access Journals) search API.

Docs: https://doaj.org/api/docs
Public endpoint, no key required for search.
"""

from __future__ import annotations

from datetime import date
from urllib.parse import quote_plus

from shared.schemas import Paper, PaperList, SourceAccessMode

from ._cache import cached
from ._http import get_json
from ._rate_limit import limit

_API = "https://doaj.org/api/search/articles"


async def _fetch(query: str, limit_: int) -> dict:
    url = f"{_API}/{quote_plus(query)}"
    return await get_json(url, params={"pageSize": limit_})


def _parse(payload: dict) -> list[Paper]:
    out: list[Paper] = []
    for hit in payload.get("results", []):
        bib = hit.get("bibjson") or {}
        title = bib.get("title") or ""
        authors = [a.get("name") or "" for a in bib.get("author") or []]
        abstract = bib.get("abstract")

        pub_date: date | None = None
        if (year := bib.get("year")):
            try:
                pub_date = date(int(year), 1, 1)
            except (TypeError, ValueError):
                pub_date = None

        url_primary: str | None = None
        pdf_url: str | None = None
        for link in bib.get("link") or []:
            if link.get("type") == "fulltext" and link.get("content_type") == "application/pdf":
                pdf_url = link.get("url")
            if not url_primary and link.get("url"):
                url_primary = link.get("url")

        identifiers = {i.get("type"): i.get("id") for i in bib.get("identifier") or []}

        out.append(
            Paper(
                title=title,
                authors=authors,
                publication_date=pub_date,
                source_platform="doaj",
                url=url_primary or f"https://doaj.org/article/{hit.get('id')}",  # type: ignore[arg-type]
                abstract=abstract,
                pdf_url=pdf_url,  # type: ignore[arg-type]
                doi=identifiers.get("doi"),
                access_mode=SourceAccessMode.api,
            )
        )
    return out


async def search(query: str, *, limit_: int = 20) -> PaperList:
    params = {"query": query, "limit": limit_}
    payload: dict = await cached(
        "doaj",
        params,
        lambda: limit("doaj", lambda: _fetch(query, limit_)),
    )
    return PaperList(query=query, papers=_parse(payload))
