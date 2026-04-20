"""Framework-agnostic infrastructure glue.

Every framework calls the same three things around its run:

    start_run(run_id, framework_name, query, provider, model)
    ensure_qdrant_collection()
    ...run the agents...
    finish_run(run_id, status, langfuse_trace, report_path)

Keeping this in ``shared/`` ensures the Postgres ledger, Qdrant state, and
Langfuse breadcrumbs all look identical across frameworks — the comparison
is about orchestration, not boilerplate.
"""

from .postgres import finish_run, start_run
from .qdrant import ensure_qdrant_collection

__all__ = [
    "ensure_qdrant_collection",
    "finish_run",
    "start_run",
]
