"""Qdrant connectivity + collection bootstrap.

v1 checks the `papers` collection exists and creates it if not. No
embeddings are written yet — that's reserved for v2 when we pick an
embedding model (likely `nomic-embed-text` via Ollama).
"""

from __future__ import annotations

import logging
import os

from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

log = logging.getLogger(__name__)

_COLLECTION = "papers"
_VECTOR_SIZE = 768  # placeholder — matches nomic-embed-text's output dim


def ensure_qdrant_collection() -> None:
    """Create the `papers` collection if it doesn't exist. No-op on failure."""
    try:
        client = QdrantClient(url=os.environ.get("QDRANT_URL", "http://qdrant:6333"))
        collections = {c.name for c in client.get_collections().collections}
        if _COLLECTION not in collections:
            client.create_collection(
                collection_name=_COLLECTION,
                vectors_config=qmodels.VectorParams(
                    size=_VECTOR_SIZE,
                    distance=qmodels.Distance.COSINE,
                ),
            )
    except Exception as e:  # noqa: BLE001
        log.warning("qdrant bootstrap failed: %s", e)
