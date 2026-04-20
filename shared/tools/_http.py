"""Shared async HTTP helpers."""

from __future__ import annotations

from typing import Any

import httpx

USER_AGENT = (
    "agentic-systems-lab/0.1 (+https://github.com/dliu-lab/agentic_systems; "
    "research workflow comparison)"
)

DEFAULT_TIMEOUT = httpx.Timeout(connect=10.0, read=30.0, write=10.0, pool=10.0)


def client() -> httpx.AsyncClient:
    """Build a preconfigured async client.

    Not a singleton — each search() call opens and closes its own client. This
    is fine for a PoC lab where concurrency per source is already limited by
    ``_rate_limit.limit``.
    """
    return httpx.AsyncClient(
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        timeout=DEFAULT_TIMEOUT,
        follow_redirects=True,
    )


async def get_json(url: str, *, params: dict[str, Any] | None = None) -> Any:
    async with client() as c:
        r = await c.get(url, params=params)
        r.raise_for_status()
        return r.json()


async def get_text(url: str, *, params: dict[str, Any] | None = None) -> str:
    async with client() as c:
        r = await c.get(url, params=params)
        r.raise_for_status()
        return r.text
