# LangGraph — Evaluation Runbook

Everything you need to run the golden-query suite (or a one-off query) against
this framework end-to-end.

## Prerequisites (once)

1. **Host Ollama** bound to all interfaces and serving the default model:
   ```bash
   OLLAMA_HOST=0.0.0.0:11434 ollama serve &
   ollama pull gemma4:31b-it-bf16     # or keep gemma4:latest for iteration
   ```
2. **`.env`** at repo root (copy from `.env.example` if missing):
   ```bash
   cp .env.example .env
   ```
3. **Shared infra** up (Postgres, Qdrant, Langfuse):
   ```bash
   docker compose up -d postgres qdrant langfuse
   ```
   Wait for `agentic-postgres` to be `healthy`.
4. **LangGraph image** built:
   ```bash
   docker compose --profile langgraph build langgraph
   ```

## Running a single query

```bash
docker compose --profile langgraph run --rm langgraph \
  python -m src.main run \
  "What are recent advances in multi-agent orchestration for LLM research agents?"
```

Optional: pin an ad-hoc source URL.

```bash
docker compose --profile langgraph run --rm langgraph \
  python -m src.main run \
  "Compare ReAct and Plan-and-Execute agent patterns" \
  --url https://arxiv.org/abs/2210.03629
```

## Running the full golden suite

Iterates `shared/datasets/golden_queries.json` and runs the LLM-as-judge on
every produced report.

```bash
docker compose --profile langgraph run --rm langgraph \
  python -m src.main eval-golden
```

## Golden queries (verbatim)

Pulled from `shared/datasets/golden_queries.json`. IDs match the run folders.

| ID | Query |
|----|-------|
| `q01-multi-agent-orchestration` | *What are recent advances in multi-agent orchestration for LLM research agents, and how do leading patterns compare?* |
| `q02-rag-long-documents` | *How do current retrieval-augmented generation systems handle long documents and structured knowledge bases?* |
| `q03-reasoning-benchmarks` | *What are the latest reasoning benchmarks for large language models, and what do they reveal about model capabilities?* |
| `q04-tool-use-open-weight` | *How do open-weight LLMs perform on tool-use tasks compared to closed-weight models in 2025?* |

## Where output lands

```
eval-results/langgraph/<run-uuid>/
├── report.md     # human-readable
├── report.json   # denormalized ResearchReport (for cross-run diffing)
├── run.json      # RunMetadata: provider, model, timings, source count
└── judge.json    # LLM-as-judge rubric scores (eval-golden only)
```

A row is also inserted into Postgres `research_runs` for dashboarding.

## Sanity-check a finished run

```bash
# Report written?
ls -la eval-results/langgraph/*/report.md | tail -5

# Judge rubric (eval-golden)
jq '.overall' eval-results/langgraph/*/judge.json

# Any non-fatal errors the graph swallowed?
jq '.errors // []' eval-results/langgraph/*/run.json

# Langfuse dashboard: http://localhost:3000
```

## Expected behaviour

- **Per-query latency**: `gemma4:31b-it-bf16` runs ~15–25 min on a workstation
  GPU (13+ LLM calls, each reasoning over ~2–6k tokens). `gemma4:latest`
  (8B Q4_K_M) does the same run in ~3–5 min at noticeably lower quality.
- **Source mix**: arXiv + Semantic Scholar + DOAJ + HAL + Papers with Code +
  MDPI (Crossref). A run typically collects 30–80 unique candidates and
  selects 6–12.
- **Non-fatal failures**: expect occasional 429s from arXiv and empty HAL /
  PwC replies — nodes log `WARNING` and move on; see `state['errors']` in
  `run.json` for the full list.

## If a run fails

Most common symptoms and the one-line diagnostic:

| Symptom | Check |
|---------|-------|
| Container hangs silently | `docker logs <container>` — usually waiting on Ollama |
| `ValueError: LLM output not parsable as JSON` | Raise `OLLAMA_NUM_CTX` in `.env` |
| `host.docker.internal:11434` connection refused | `OLLAMA_HOST=0.0.0.0:11434 ollama serve` was not used |
| Langfuse handler warnings | Expected — Langfuse v2 server + v4 SDK mismatch; tracing no-ops |
| Only 1 source in report | arXiv rate-limited earlier; wait 10+ min between runs or clear `shared/tools/_cache_data/` |

## Switching model for iteration

Fast smoke test (8B, ~3 min):
```bash
echo 'OLLAMA_MODEL=gemma4:latest' >> .env  # overrides earlier OLLAMA_MODEL line
```
Revert to full-quality:
```bash
sed -i '' '/^OLLAMA_MODEL=gemma4:latest$/d' .env
```
