# CrewAI — Evaluation Runbook

Same shape as `../langgraph/EVAL.md`. Prerequisites (Ollama, shared infra,
`.env`) are identical and set up once at repo root.

## Build

```bash
docker compose --profile crewai build crewai
```

## Single query

```bash
docker compose --profile crewai run --rm crewai \
  python -m src.main run \
  "What are recent advances in multi-agent orchestration for LLM research agents?"
```

Pin an ad-hoc URL:
```bash
docker compose --profile crewai run --rm crewai \
  python -m src.main run "Compare ReAct and Plan-and-Execute patterns" \
  --url https://arxiv.org/abs/2210.03629
```

## Golden suite + judge

```bash
docker compose --profile crewai run --rm crewai \
  python -m src.main eval-golden
```

## Golden queries (same 4 as LangGraph)

| ID | Query |
|----|-------|
| `q01-multi-agent-orchestration` | *What are recent advances in multi-agent orchestration for LLM research agents, and how do leading patterns compare?* |
| `q02-rag-long-documents` | *How do current retrieval-augmented generation systems handle long documents and structured knowledge bases?* |
| `q03-reasoning-benchmarks` | *What are the latest reasoning benchmarks for large language models, and what do they reveal about model capabilities?* |
| `q04-tool-use-open-weight` | *How do open-weight LLMs perform on tool-use tasks compared to closed-weight models in 2025?* |

## Where output lands

```
eval-results/crewai/<run-uuid>/
├── report.md
├── report.json
├── run.json
└── judge.json    # eval-golden only
```

Files are byte-compatible with LangGraph's output — you can diff
`eval-results/langgraph/<id>/report.json` against
`eval-results/crewai/<id>/report.json` directly to compare frameworks on
the same query.

## Sanity-check after a run

```bash
# Judge scores for CrewAI
jq '{overall: .overall, source_coverage: .source_coverage.score, claim_grounding: .claim_grounding.score}' eval-results/crewai/*/judge.json

# Head-to-head with LangGraph on the same query
diff -u \
  <(jq .executive_summary eval-results/langgraph/<id>/report.json) \
  <(jq .executive_summary eval-results/crewai/<id>/report.json)
```

## Expected behaviour

- **Latency**: similar to LangGraph — driven by the model, not the
  framework. ~15–25 min per query on `gemma4:31b-it-bf16`; ~3–5 min on
  `gemma4:latest`.
- **Token usage**: slightly higher than LangGraph on the analysis crew
  because each task sees the prior task's full text output in context.
  Expect ~10–20% more input tokens across the 5-task chain.
- **Structured-output failures**: CrewAI's agent loop has built-in
  retry-on-bad-output (`max_iter=3`), so pure-JSON parse errors should be
  rarer than with LangGraph. When they do happen, fallback paths kick in
  the same way.

## If a run fails

| Symptom | Check |
|---------|-------|
| `LiteLLM Error: model not found` | Make sure `OLLAMA_MODEL` has the `ollama/` prefix prepended correctly in `src/llm.py` |
| `ValueError: LLM output not parsable as JSON` | Raise `OLLAMA_NUM_CTX` (default 16384) or switch to `gemma4:latest` for smoke runs |
| Analysis crew hangs on task 3+ | Each task sees cumulative prior output — check if context length has blown past `num_ctx` |
| `sqlite3.OperationalError` | Something turned on `Crew(memory=True)` — v1 should stay memoryless |
