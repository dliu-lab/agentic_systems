# Build context is the WORKSPACE ROOT (set in docker-compose.yml) so shared/ is
# reachable inside the container.
#
# Build: docker compose --profile crewai build
# Run:   docker compose run --rm crewai python -m src.main run "<query>"

FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

COPY --from=ghcr.io/astral-sh/uv:0.5.14 /uv /usr/local/bin/uv

WORKDIR /workspace

# --- Shared modules (workspace root) ---
COPY pyproject.toml ./
COPY shared/ ./shared/

# --- Framework-specific ---
COPY frameworks/crewai/pyproject.toml ./frameworks/crewai/pyproject.toml
COPY frameworks/crewai/src/ ./frameworks/crewai/src/

RUN uv venv /workspace/.venv && \
    . /workspace/.venv/bin/activate && \
    uv pip install -e ./frameworks/crewai

ENV PATH="/workspace/.venv/bin:${PATH}" \
    PYTHONPATH="/workspace:/workspace/frameworks/crewai"

WORKDIR /workspace/frameworks/crewai
CMD ["python", "-m", "src.main", "--help"]
