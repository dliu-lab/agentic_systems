"""arXiv search via the official export API.

Docs: https://info.arxiv.org/help/api/user-manual.html
Response is Atom XML.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import date, datetime

from shared.schemas import Paper, PaperList, SourceAccessMode

from ._cache import cached
from ._http import get_text
from ._rate_limit import limit

# HTTPS direct — using http:// returns 301 on every call, which arXiv counts
# toward its rate budget and trips 429s fast.
_API = "https://export.arxiv.org/api/query"
_ATOM = "{http://www.w3.org/2005/Atom}"
_ARXIV_ID_RE = re.compile(r"arxiv\.org/abs/([^v\s]+)(v\d+)?")


async def _fetch(query: str, limit_: int) -> str:
    return await get_text(
        _API,
        params={
            "search_query": f"all:{query}",
            "start": 0,
            "max_results": limit_,
            "sortBy": "relevance",
            "sortOrder": "descending",
        },
    )


def _parse(atom_xml: str) -> list[Paper]:
    root = ET.fromstring(atom_xml)
    papers: list[Paper] = []
    for entry in root.findall(f"{_ATOM}entry"):
        url = (entry.findtext(f"{_ATOM}id") or "").strip()
        arxiv_id = None
        m = _ARXIV_ID_RE.search(url)
        if m:
            arxiv_id = m.group(1)

        pdf_url: str | None = None
        for link in entry.findall(f"{_ATOM}link"):
            if link.get("title") == "pdf":
                pdf_url = link.get("href")
                break

        published_raw = (entry.findtext(f"{_ATOM}published") or "").strip()
        pub_date: date | None = None
        if published_raw:
            try:
                pub_date = datetime.fromisoformat(published_raw.replace("Z", "+00:00")).date()
            except ValueError:
                pub_date = None

        authors = [
            (a.findtext(f"{_ATOM}name") or "").strip()
            for a in entry.findall(f"{_ATOM}author")
            if a.findtext(f"{_ATOM}name")
        ]

        papers.append(
            Paper(
                title=(entry.findtext(f"{_ATOM}title") or "").strip().replace("\n", " "),
                authors=authors,
                publication_date=pub_date,
                source_platform="arxiv",
                url=url,  # type: ignore[arg-type]
                canonical_url=url,  # type: ignore[arg-type]
                abstract=(entry.findtext(f"{_ATOM}summary") or "").strip() or None,
                pdf_url=pdf_url,  # type: ignore[arg-type]
                arxiv_id=arxiv_id,
                access_mode=SourceAccessMode.api,
            )
        )
    return papers


async def search(query: str, *, limit_: int = 20) -> PaperList:
    params = {"query": query, "limit": limit_}
    xml_text: str = await cached(
        "arxiv",
        params,
        lambda: limit("arxiv", lambda: _fetch(query, limit_)),
    )
    return PaperList(query=query, papers=_parse(xml_text))
