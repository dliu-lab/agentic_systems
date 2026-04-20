"""Research-source tools.

Every module here exposes at minimum:

    async def search(query: str, *, limit_: int = 20) -> PaperList

Every call goes through ``_cache.cached`` and ``_rate_limit.limit`` so that
politeness and reproducibility are free at the call site.
"""

from .arxiv import search as search_arxiv
from .doaj import search as search_doaj
from .hal import search as search_hal
from .mdpi import search as search_mdpi
from .paperswithcode import search as search_paperswithcode
from .semantic_scholar import search as search_semantic_scholar

__all__ = [
    "search_arxiv",
    "search_doaj",
    "search_hal",
    "search_mdpi",
    "search_paperswithcode",
    "search_semantic_scholar",
]
