"""Per-source polite-rate delays.

Keeps us a good citizen on free APIs. Rates follow published guidance
(arXiv: 3s minimum between calls; Semantic Scholar: honor documented limits).
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import TypeVar

T = TypeVar("T")

# Minimum seconds between calls per source.
# arXiv's official guidance is 3s, but their 429 kicks in below ~5s in
# practice from cloud / Docker IPs. Semantic Scholar is generous without a
# key but starts throttling unkeyed callers under bursty load.
_MIN_INTERVAL: dict[str, float] = {
    "arxiv": 5.0,
    "semantic_scholar": 1.5,
    "doaj": 1.0,
    "hal": 1.0,
    "paperswithcode": 1.0,
    "mdpi": 1.0,
    "crossref": 1.0,
}

_last_call: dict[str, float] = {}
_locks: dict[str, asyncio.Lock] = {}


def _lock(source: str) -> asyncio.Lock:
    if source not in _locks:
        _locks[source] = asyncio.Lock()
    return _locks[source]


async def limit(source: str, fn: Callable[[], Awaitable[T]]) -> T:
    """Serialize calls per source and enforce the configured min-interval."""
    min_interval = _MIN_INTERVAL.get(source, 0.0)
    async with _lock(source):
        if min_interval > 0:
            elapsed = time.monotonic() - _last_call.get(source, 0.0)
            wait = min_interval - elapsed
            if wait > 0:
                await asyncio.sleep(wait)
        try:
            return await fn()
        finally:
            _last_call[source] = time.monotonic()
