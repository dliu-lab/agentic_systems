# LangGraph — Reference Implementation

LangGraph is the reference framework for this lab. Every other framework is
evaluated by comparing its behaviour against this one on the same 9-agent
research workflow, the same shared tools, and the same golden queries.

## What's here

| File | Role |
|------|------|
| `src/state.py`   | `ResearchState` TypedDict — the single channel every node reads/writes |
| `src/llm.py`     | `build_llm(ProviderConfig)` — provider-neutral `BaseChatModel` factory |
| `src/nodes.py`   | 9 node factories (`make_planner_node`, `make_source_discovery_node`, …) |
| `src/graph.py`   | `build_graph(llm)` — assembles the linear StateGraph with `MemorySaver` |
| `src/infra.py`   | Postgres `research_runs` writes + Qdrant collection bootstrap |
| `src/output.py`  | Writes `report.md`, `report.json`, `run.json` under `eval-results/langgraph/<run-id>/` |
| `src/main.py`    | Typer CLI — `run` (single query) and `eval-golden` (full golden set) |

Nothing here is framework-agnostic on purpose — `shared/` holds the baselines
(tools, schemas, prompts, evals). If you find yourself writing something
generic here, it probably belongs in `shared/` instead.

## Running

**Prereqs:** Ollama running on the host with the default model
(`gemma4:31b-it-bf16`), and the shared infra (Postgres, Qdrant, Langfuse)
up via `docker compose up -d postgres qdrant langfuse`.

```bash
# One-off query
docker compose --profile langgraph run --rm langgraph \
  python -m src.main run "Compare recent multi-agent orchestration frameworks"

# With an ad-hoc URL pinned as a source
docker compose --profile langgraph run --rm langgraph \
  python -m src.main run "..." --url https://arxiv.org/abs/2401.00001

# Full golden suite (writes judge.json next to each report)
docker compose --profile langgraph run --rm langgraph \
  python -m src.main eval-golden
```

Outputs land in `eval-results/langgraph/<run-id>/`:
- `report.md` — human-readable
- `report.json` — denormalized `ResearchReport` for cross-run diffing
- `run.json` — `RunMetadata` (provider, model, timing, source count)
- `judge.json` — LLM-as-judge scores (golden runs only)

## Tracing

Langfuse is wired via `CallbackHandler` in `src/main.py::_langfuse_handler`.
Set `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` in `.env` — otherwise
the handler no-ops and the run still completes. Traces land at
`http://localhost:3000` (default Langfuse port).

## Checkpointing

v1 uses `MemorySaver()` — checkpoints die with the process. The Postgres
checkpoint schema migration is a v2 TODO (see `notes.md` §v2 TODOs).
`thread_id = str(run_id)` is already threaded through, so switching to
`PostgresSaver` is a one-line swap in `src/graph.py`.

## Study this first if you want to understand the lab

Read in order:
1. `../../shared/schemas/` — the contract every framework must produce
2. `../../shared/prompts/agents.py` — the 9 canonical prompts (identical across frameworks)
3. `src/state.py` — how LangGraph represents the shared contract
4. `src/graph.py` — how the 9 nodes compose
5. `notes.md` — mental model, agent lifecycle, and what LangGraph asks of you
