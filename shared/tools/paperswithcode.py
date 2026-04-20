"""Papers with Code search API.

Docs: https://paperswithcode.com/api/v1/docs/
Public read endpoints, no key required.
"""

from __future__ import annotations

from datetime import date

from shared.schemas import Paper, PaperList, SourceAccessMode

from ._cache import cached
from ._http import get_json
from ._rate_limit import limit

_API = "https://paperswithcode.com/api/v1/papers/"


async def _fetch(query: str, limit_: int) -> dict:
    return await get_json(
        _API,
        params={"q": query, "items_per_page": limit_},
    )


def _parse(payload: dict) -> list[Paper]:
    out: list[Paper] = []
    for item in payload.get("results", []) or []:
        pub_raw = item.get("published")
        pub_date: date | None = None
        if isinstance(pub_raw, str):
            try:
                pub_date = date.fromisoformat(pub_raw[:10])
            except ValueError:
                pub_date = None

        url_abs = item.get("url_abs") or item.get("url_pdf") or ""
        out.append(
            Paper(
                title=item.get("title") or "",
                authors=item.get("authors") or [],
                publication_date=pub_date,
                source_platform="paperswithcode",
                url=url_abs,  # type: ignore[arg-type]
                canonical_url=url_abs,  # type: ignore[arg-type]
                abstract=item.get("abstract"),
                pdf_url=item.get("url_pdf"),  # type: ignore[arg-type]
                code_url=None,  # PwC repo lookup is a separate endpoint; skipped in v1
                arxiv_id=(item.get("arxiv_id") or None),
                doi=item.get("doi"),
                access_mode=SourceAccessMode.api,
            )
        )
    return out


async def search(query: str, *, limit_: int = 20) -> PaperList:
    params = {"query": query, "limit": limit_}
    payload: dict = await cached(
        "paperswithcode",
        params,
        lambda: limit("paperswithcode", lambda: _fetch(query, limit_)),
    )
    return PaperList(query=query, papers=_parse(payload))
