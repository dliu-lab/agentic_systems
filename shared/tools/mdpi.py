"""MDPI search via Crossref metadata.

MDPI does not publish a general search API. Per README §Research Sources,
we fetch MDPI metadata via Crossref and filter by publisher. This keeps
us away from scraping MDPI pages (which can trigger robot checks).

Crossref docs: https://api.crossref.org
"""

from __future__ import annotations

from datetime import date

from shared.schemas import Paper, PaperList, SourceAccessMode

from ._cache import cached
from ._http import get_json
from ._rate_limit import limit

_API = "https://api.crossref.org/works"


async def _fetch(query: str, limit_: int) -> dict:
    return await get_json(
        _API,
        params={
            "query": query,
            "rows": limit_,
            "filter": "member:1968",  # Crossref member ID for MDPI AG
            "select": "DOI,title,author,abstract,issued,URL,link,container-title",
        },
    )


def _parse(payload: dict) -> list[Paper]:
    out: list[Paper] = []
    for item in ((payload.get("message") or {}).get("items") or []):
        titles = item.get("title") or []
        title = titles[0] if titles else ""
        authors = [
            f"{a.get('given', '')} {a.get('family', '')}".strip()
            for a in item.get("author") or []
        ]

        pub_date: date | None = None
        parts = ((item.get("issued") or {}).get("date-parts") or [[]])[0]
        if parts:
            try:
                pub_date = date(*(int(p) for p in parts + [1, 1][: 3 - len(parts)]))
            except (TypeError, ValueError):
                pub_date = None

        pdf_url: str | None = None
        for link in item.get("link") or []:
            if link.get("content-type") == "application/pdf":
                pdf_url = link.get("URL")
                break

        out.append(
            Paper(
                title=title,
                authors=authors,
                publication_date=pub_date,
                source_platform="mdpi",
                url=item.get("URL") or "",  # type: ignore[arg-type]
                canonical_url=item.get("URL"),  # type: ignore[arg-type]
                abstract=item.get("abstract"),
                pdf_url=pdf_url,  # type: ignore[arg-type]
                doi=item.get("DOI"),
                access_mode=SourceAccessMode.api,
            )
        )
    return out


async def search(query: str, *, limit_: int = 20) -> PaperList:
    params = {"query": query, "limit": limit_}
    payload: dict = await cached(
        "mdpi",
        params,
        lambda: limit("mdpi", lambda: _fetch(query, limit_)),
    )
    return PaperList(query=query, papers=_parse(payload))
