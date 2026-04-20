"""HAL (Hyper Articles en Ligne) search API.

Docs: https://api.archives-ouvertes.fr/docs/search
Public endpoint, no key required.
"""

from __future__ import annotations

from datetime import date

from shared.schemas import Paper, PaperList, SourceAccessMode

from ._cache import cached
from ._http import get_json
from ._rate_limit import limit

_API = "https://api.archives-ouvertes.fr/search/"
_FIELDS = (
    "docid,uri_s,title_s,authFullName_s,abstract_s,publicationDate_s,"
    "doiId_s,arxivId_s,files_s"
)


async def _fetch(query: str, limit_: int) -> dict:
    return await get_json(
        _API,
        params={
            "q": query,
            "rows": limit_,
            "fl": _FIELDS,
            "wt": "json",
        },
    )


def _parse(payload: dict) -> list[Paper]:
    out: list[Paper] = []
    for doc in (payload.get("response") or {}).get("docs", []) or []:
        titles = doc.get("title_s") or []
        title = titles[0] if titles else ""
        authors = doc.get("authFullName_s") or []
        abstracts = doc.get("abstract_s") or []
        abstract = abstracts[0] if abstracts else None
        pub_raw = doc.get("publicationDate_s")
        pub_date: date | None = None
        if isinstance(pub_raw, str):
            try:
                pub_date = date.fromisoformat(pub_raw[:10])
            except ValueError:
                pub_date = None

        files = doc.get("files_s") or []
        pdf_url = next((f for f in files if f.lower().endswith(".pdf")), None)

        out.append(
            Paper(
                title=title,
                authors=authors,
                publication_date=pub_date,
                source_platform="hal",
                url=doc.get("uri_s") or "",  # type: ignore[arg-type]
                canonical_url=doc.get("uri_s"),  # type: ignore[arg-type]
                abstract=abstract,
                pdf_url=pdf_url,  # type: ignore[arg-type]
                doi=doc.get("doiId_s"),
                arxiv_id=doc.get("arxivId_s"),
                access_mode=SourceAccessMode.api,
            )
        )
    return out


async def search(query: str, *, limit_: int = 20) -> PaperList:
    params = {"query": query, "limit": limit_}
    payload: dict = await cached(
        "hal",
        params,
        lambda: limit("hal", lambda: _fetch(query, limit_)),
    )
    return PaperList(query=query, papers=_parse(payload))
