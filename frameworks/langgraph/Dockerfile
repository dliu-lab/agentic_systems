# Build context is the WORKSPACE ROOT (set in docker-compose.yml) so that
# the container has access to /workspace/shared/.
#
# Build: docker compose --profile langgraph build
# Run:   docker compose run --rm langgraph python -m src.main "<query>"

FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# uv for fast, reproducible installs
COPY --from=ghcr.io/astral-sh/uv:0.5.14 /uv /usr/local/bin/uv

WORKDIR /workspace

# --- Shared modules (the workspace root) ---
COPY pyproject.toml ./
COPY shared/ ./shared/

# --- Framework-specific ---
COPY frameworks/langgraph/pyproject.toml ./frameworks/langgraph/pyproject.toml
COPY frameworks/langgraph/src/ ./frameworks/langgraph/src/

# Install into a single venv at /workspace/.venv
RUN uv venv /workspace/.venv && \
    . /workspace/.venv/bin/activate && \
    uv pip install -e ./frameworks/langgraph

ENV PATH="/workspace/.venv/bin:${PATH}" \
    PYTHONPATH="/workspace:/workspace/frameworks/langgraph"

WORKDIR /workspace/frameworks/langgraph
# No ENTRYPOINT — compose `command:` and `docker compose run <svc> <args>` both
# override CMD only, so leaving ENTRYPOINT unset lets users pass a full python
# invocation without it getting prefixed with a second `python`.
CMD ["python", "-m", "src.main", "--help"]
