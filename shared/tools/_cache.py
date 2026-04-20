"""Filesystem cache for tool responses.

Keyed by ``(source_name, canonicalized_params)``. TTL defaults to
``TOOL_CACHE_TTL_HOURS`` from env (24h). Intended for dev iteration — you
can safely wipe ``shared/tools/_cache_data/`` anytime.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any, TypeVar

_CACHE_ROOT = Path(os.environ.get("TOOL_CACHE_DIR", "shared/tools/_cache_data"))
_TTL_SECONDS = int(os.environ.get("TOOL_CACHE_TTL_HOURS", "24")) * 3600

T = TypeVar("T")


def _key(source: str, params: dict[str, Any]) -> Path:
    canonical = json.dumps(params, sort_keys=True, ensure_ascii=False, default=str)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
    return _CACHE_ROOT / source / f"{digest}.json"


def read(source: str, params: dict[str, Any]) -> Any | None:
    path = _key(source, params)
    if not path.exists():
        return None
    if time.time() - path.stat().st_mtime > _TTL_SECONDS:
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def write(source: str, params: dict[str, Any], payload: Any) -> None:
    path = _key(source, params)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, default=str),
        encoding="utf-8",
    )


async def cached(
    source: str,
    params: dict[str, Any],
    fetch: Callable[[], Awaitable[T]],
) -> T:
    """Look up (source, params) in the cache; otherwise invoke ``fetch`` and store."""
    hit = read(source, params)
    if hit is not None:
        return hit  # type: ignore[return-value]
    value = await fetch()
    write(source, params, value)
    return value
