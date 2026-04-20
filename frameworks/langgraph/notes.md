# LangGraph — Study Notes

These notes answer the questions the per-framework spec asks us to cover, in
the order they matter for building up a mental model. Keep them honest — if
something in here is no longer true after a refactor, update it.

---

## Core concepts

LangGraph is a thin state-machine layer on top of LangChain. You don't
describe agents as conversational entities; you describe **nodes** (functions
that mutate a typed state blob) wired together by **edges** in a
`StateGraph`. A run is a traversal of that graph, driven by a checkpointer
that persists the state blob after each node.

The four primitives you actually use:

1. **State schema** — a `TypedDict` (or pydantic model) declaring every field
   a node might read or write. We use `ResearchState` in `src/state.py`.
2. **Nodes** — plain async callables `(state) -> partial_state_dict`. The
   returned dict is *merged* into state; fields you don't touch are preserved.
3. **Edges** — `add_edge(a, b)` for static flow, `add_conditional_edges(a, fn, map)`
   for branching on a node's output. We only use static edges in v1.
4. **Checkpointer** — `MemorySaver` (in-process) or `PostgresSaver` (durable)
   writes state after each node keyed by `thread_id`.

## Mental model

> LangGraph ≈ "Airflow for LLM calls, with one typed blackboard."

The blackboard is `ResearchState`. Each node is an isolated function: reads
whatever it needs from the blackboard, appends its contribution, never
mutates another node's slice. This is deliberately unlike "agent as
conversation" frameworks (Pydantic AI, OpenAI Agents SDK) where the primary
abstraction is a chat loop.

Concrete consequence: when a node fails we append to
`state["errors"]` and let the graph continue. The downstream writer node
sees the failure record and decides whether it has enough to produce a
report. There's no `try/except` around the whole graph — failures are data.

## Agent lifecycle

A run is born in `src/main.py::_run_one`:

1. `uuid4()` → `run_id`; `start_run()` inserts a row in `research_runs` with
   `status = 'running'`.
2. `ensure_qdrant_collection()` bootstraps the `papers` collection if
   missing (no embeddings written in v1 — connectivity check only).
3. `build_llm(config)` returns a LangChain `BaseChatModel` matching the
   provider in `.env`.
4. `build_graph(llm)` assembles the 9-node graph and compiles it with
   `MemorySaver`.
5. `graph.ainvoke(initial_state, config={"configurable": {"thread_id": str(run_id)}, "callbacks": [...]})`
   runs the traversal; Langfuse callbacks (if keys are set) capture every
   LLM call into a single trace.
6. `write_run()` writes `report.md`/`report.json`/`run.json`;
   `finish_run()` flips the Postgres row to `completed`.

Node order is linear in v1:

```
START → source_intake → planner → source_discovery → source_validation
      → paper_selection → summarizer → comparison → writer → critic → END
```

Retry and branching are deferred to v2 (see below). Today every node runs
exactly once.

## State and memory

| Kind | How LangGraph handles it | Where we use it |
|------|--------------------------|-----------------|
| **Run-scoped state** | `ResearchState` TypedDict passed through the graph | papers, summaries, errors |
| **Checkpoint / resumable state** | `MemorySaver` in v1 (in-process only); `PostgresSaver` later | `thread_id = run_id` already wired |
| **Long-term memory** | External — Qdrant collection `papers` | reserved for v2 embeddings |
| **Conversational memory** | Not used — this workflow is single-turn per query |

Gotcha we hit: returning `{"errors": [e]}` from a node **replaces** the
errors list by default. LangGraph's default reducer for a field is "last
write wins" unless you annotate it. We declare
`errors: Annotated[list[str], operator.add]` in `ResearchState` so nodes
can return single-element lists and they concatenate correctly. Any
framework you port this to needs an equivalent accumulator story — watch
for it in the comparison write-up.

## Tool usage

LangGraph has a `ToolNode` helper, but we **don't use it** here. Our tools
are plain async functions in `shared/tools/` (arxiv, semantic_scholar, doaj,
hal, paperswithcode, mdpi), and the nodes that need them just `await` them
directly. Reasons:

- The tool choices in this workflow are deterministic per node
  (discovery hits all 6 sources; validation re-fetches by canonical ID),
  so there's no value in exposing them to the LLM as a tool-calling surface.
- Going through `ToolNode` would couple our shared tools to LangChain's
  `BaseTool` interface, which hurts portability to frameworks that have
  their own tool abstraction (CrewAI, LlamaIndex, Pydantic AI).

**Shared baseline** — caching (`shared/tools/_cache.py`) and rate limiting
(`shared/tools/_rate_limit.py`) live below every source, so all frameworks
hit the same per-source politeness budget and the same cache hit/miss
profile.

## Orchestration

Linear DAG. No conditional edges, no cycles, no human-in-the-loop. This is
intentional for v1 — we want a clean baseline that every other framework
can mirror. Branching complexity is a framework-capability question we
answer in v2 (§v2 TODOs).

Parallelism lives **inside** nodes, not between them: `source_discovery`
fans out `subtopics × 6 sources` concurrent fetches via `asyncio.gather`,
capped at 12 queries × 6 sources to protect rate limits. Between nodes the
graph is strictly sequential.

## Observability

Langfuse via `CallbackHandler`. The handler is attached at `graph.ainvoke`
time (not at compile time), so each run gets its own trace keyed by
`run_id`. The handler is best-effort — `_langfuse_handler()` returns `[]`
on any import or config failure and the run continues without tracing.

Langfuse's dashboard gives us token counts and cost per run "for free"
(it knows the model pricing); we don't roll our own cost accounting.

`research_runs` in Postgres is the authoritative ledger:
`run_id, framework, query, started_at, finished_at, status, provider, model, report_path`.
That's what the cross-framework comparison dashboard (v2) will query.

## Error handling and retries

- **LLM JSON parse failures**: `_llm_json()` in `src/nodes.py` strips code
  fences and extracts the first `{...}` block. If parse still fails, the
  node appends to `state["errors"]` and returns a safe default (empty list,
  stub report, etc.).
- **Tool failures**: each shared tool wraps network calls in try/except and
  returns `[]` on failure; the upstream node sees an empty source list,
  not an exception.
- **Infra failures**: `start_run`, `finish_run`, and `ensure_qdrant_collection`
  swallow exceptions with a warning log — infra hiccups should never kill a
  research run (the report is the deliverable).
- **No retries in v1**: LangGraph supports `retry_policy` per node; we'll
  add it in v2 once we have telemetry on which nodes flake.

## What LangGraph makes hard / easy

**Easy**
- Typed state across a multi-step workflow — `TypedDict` + reducers is the
  right level of abstraction for this kind of pipeline.
- Swapping checkpointer from memory → Postgres is a one-liner once the
  schema is migrated.
- Plugging in Langfuse via the LangChain callback hook — zero framework-level
  instrumentation code.

**Awkward**
- Default reducers silently overwrite. You have to know to annotate
  accumulator fields. We hit this twice.
- Nothing stops a node from returning a field the TypedDict doesn't declare;
  mypy catches it, runtime doesn't. Keep `strict = true` in pyproject.
- Parallel node execution across the graph (as opposed to within a node)
  requires conditional edges + a merge node. We deliberately punted on this
  for v1 parity across frameworks.
- The `BaseChatModel` abstraction is leaky when you need structured outputs.
  We use plain `.ainvoke()` + JSON-in-prompt rather than
  `with_structured_output()` because the latter has inconsistent behaviour
  across `ChatOllama` vs `ChatOpenAI` vs `ChatAnthropic`.

## v2 TODOs

- [ ] Migrate checkpointer to `PostgresSaver` (needs `langgraph_checkpoints`
      schema migration in `infra/postgres/init.sql`).
- [ ] Add per-node `retry_policy` with exponential backoff for LLM calls.
- [ ] Conditional edge from `critic` back to `writer` when `critique`
      flags factual issues (human-in-the-loop-free revision loop).
- [ ] Wire real embeddings into `ensure_qdrant_collection` — pick between
      `nomic-embed-text` (Ollama, local) and an OpenAI/Google embedding for
      comparison.
- [ ] `structured_output` experiment: compare reliability of
      `with_structured_output()` against our in-house `_llm_json` helper
      across providers.
