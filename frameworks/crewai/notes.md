# CrewAI — Study Notes

Answers the per-framework spec's notes questions for CrewAI. Direct
comparisons with the LangGraph baseline are called out inline so the
cross-framework write-up can lift them later.

---

## Core concepts

CrewAI has four primitives (in rising order of abstraction):

1. **LLM** — a LiteLLM-backed model adapter. `LLM(model="ollama/gemma4:31b-it-bf16", base_url=...)`.
2. **Agent** — persona + tools + LLM. Defined by `role`, `goal`, `backstory`. The backstory is effectively the system prompt.
3. **Task** — a unit of work assigned to an Agent. Has a `description`, `expected_output`, optional `context` (upstream tasks whose outputs become input), optional `output_pydantic`/`output_json` for structured return.
4. **Crew** — a collection of Agents + Tasks plus a `process` (`sequential` or `hierarchical`). `crew.kickoff()` runs the tasks; outputs are attached back to each Task object.

On top of those, **Flow** (CrewAI ≥0.70) is a separate orchestration primitive for chaining deterministic Python steps with Crew calls. `@start()` marks the entry step, `@listen(prior)` marks a downstream step. State is a typed pydantic model accessible at `self.state`.

## Mental model

> CrewAI ≈ "writers' room of role-playing agents, glued together by a deterministic Flow when you need pre/post processing."

The Crew is where CrewAI shines — tasks chain naturally, each task's output flows into the next via `context=[t_prev]`, and the LLM sees a *narrative* of accumulating deliverables. That's noticeably more ergonomic than LangGraph's typed-dict blackboard for linear LLM chains.

The Flow is where CrewAI becomes practical. In pure-Crew mode, every step is LLM-driven — you'd need an agent to "decide" to call arxiv, which blurs the workflow and burns tokens. Flow gives you plain Python `async def` steps alongside crew invocations, which is the honest shape for any real workflow that does I/O.

## Lifecycle of a run

1. `main._run_one` writes a row to `research_runs`, builds an `LLM` via LiteLLM, constructs `ResearchFlow(llm=...)`.
2. `flow.state.query = ...` etc. — Flow state is initialized by the generic parameter; we mutate it before kickoff.
3. `flow.kickoff()` — runs `intake` (the `@start()` step), then each `@listen()` step in dependency order.
4. Two of the steps invoke nested `Crew.kickoff()`:
   - `plan` — 1 task, produces subtopics JSON.
   - `analyze` — 5 tasks, produces selection/summaries/comparison/report/critique JSONs.
5. After the flow finishes, `main` writes `report.md` / `report.json` / `run.json` via `shared.output.write_run("crewai", ...)` and flips the Postgres row to `completed`.

## State and memory

| Kind | How CrewAI handles it | Where we use it |
|------|-----------------------|-----------------|
| **Flow state** | Typed pydantic model (`Flow[ResearchState]`) — `self.state.<field>` | Entire run blackboard |
| **Task context** | Upstream task outputs passed by `context=[t_prev]` — the LLM sees them verbatim | Analysis crew's 5-task chain |
| **Crew memory** | Optional `Crew(memory=True)` — persists to SQLite via RAGCache | **Off** in v1 for fair comparison with LangGraph |
| **Long-term memory** | External — same Qdrant `papers` collection as other frameworks | Reserved for v2 |

The big behavioral difference from LangGraph: **CrewAI task context is *unstructured* text** (the prior task's raw string output), not a typed dict. This is great for LLM ergonomics (the model reads it as continuing the conversation) and bad for Python correctness (you have to re-parse JSON on the receiving side, hoping the LLM didn't wander).

## Tool usage

CrewAI has its own `BaseTool` abstraction (`crewai.tools`) and the ability for Agents to call tools during a Task. We **don't use** this layer here, for the same reason LangGraph doesn't use `ToolNode`: our tool selection is deterministic per stage (discovery always hits 6 sources), so exposing tools to the LLM would only add token cost and non-determinism.

Instead, the three tool-heavy stages (source intake, discovery, validation) are plain Python in Flow steps. The shared tools at `shared/tools/*` — with their caching and rate limiting — are identical to what LangGraph uses.

**If** we needed an LLM to *decide* which sources to hit, CrewAI's Tool abstraction would be a natural fit. We'll come back to this in v2 as a comparison experiment.

## Orchestration

**Linear** via Flow. No branching, no cycles, no human-in-the-loop. Same shape as LangGraph v1 for fair comparison.

**Parallelism inside a step**: the `discover` step fans out queries × 6 sources via `asyncio.gather` (capped at 12 queries × 6 sources). Between Flow steps, execution is strictly sequential.

**Parallelism between Crew tasks**: CrewAI also offers `Process.hierarchical` where a manager agent delegates; we don't use it because it makes behavior non-deterministic across runs, which ruins comparability.

## Observability

LiteLLM is CrewAI's LLM layer, and LiteLLM has first-class Langfuse integration via `litellm.success_callback = ["langfuse"]`. We wire this up in `main._configure_litellm_callbacks()`. Best-effort: missing keys → no-op.

Unlike LangGraph, there's no explicit `CallbackHandler` injection; LiteLLM captures every call globally. Simpler config, slightly less control over trace naming (you can't scope a handler to a single `kickoff()` easily).

`research_runs` in Postgres uses the shared helpers — same row shape as LangGraph, so cross-framework dashboards work out of the box.

## Error handling

- **LLM JSON parse failures**: every crew kickoff is wrapped in try/except; failures append to `state.errors` and fallbacks kick in (writer produces a stub report, selector falls back to most-recent 8).
- **Tool failures**: identical to LangGraph — each `shared/tools/*` function catches network errors and returns `[]`.
- **Infra failures**: `start_run` / `finish_run` / `ensure_qdrant_collection` swallow exceptions with a warning log.
- **No retries in v1**. CrewAI's `Agent(max_iter=3)` gives the LLM up to 3 reasoning passes per task, which is CrewAI's built-in "try again if the output smells wrong" loop. We keep it at 3 (CrewAI default) for now.

## What CrewAI makes hard / easy

**Easy**
- Sequential multi-agent LLM chains — task context flows naturally without typed state plumbing.
- Role/goal/backstory prompt composition reads nicely; prompts are structured artifacts, not stringly-typed system messages.
- LiteLLM means swapping providers is trivial (`ollama/xxx` → `anthropic/claude-sonnet-4-6`). No `if provider == ...` branching inside agents.
- Nested Crews inside a Flow compose cleanly.

**Awkward**
- Task outputs are raw strings, not typed objects. Even when you use `output_pydantic`, you get the parsed object *and* the raw string, and downstream tasks only see the string in their context. So we parse JSON twice: once inside CrewAI, once in our Python.
- Flow's state auto-initialization expects default-constructible pydantic models — we default-factory every field that isn't trivially typed, which is noise.
- Agents with `verbose=True` dump a *lot* of chain-of-thought to stdout; `verbose=False` is almost mandatory for programmatic use but then you lose mid-run visibility.
- CrewAI's own memory layer (RAGCache, SQLite) is opt-in but leaks into config if you're not careful — `Crew(memory=True)` starts a background SQLite file in the working directory.

## Direct comparison vs LangGraph (v1)

| Dimension | LangGraph | CrewAI |
|-----------|-----------|--------|
| State | TypedDict w/ reducers — `operator.add` for accumulators | Pydantic model, manual field assignment |
| Prompt composition | Plain strings passed to `BaseChatModel` | `role/goal/backstory` — structured |
| Inter-step data | Typed fields; you read `state["summarized"]` | LLM sees prior task output as text; Python re-parses |
| Tool integration | Either plain Python or `ToolNode` — we use plain Python | `BaseTool` for agent-driven; plain Python in Flow steps — we use latter |
| Parallelism across stages | `add_edge` fan-out + conditional edges | Not supported for Tasks (sequential or hierarchical) |
| Persistence / checkpointing | MemorySaver / PostgresSaver | Flow has no native checkpoint story |
| Observability | LangChain Callbacks — scoped per `ainvoke` | Global LiteLLM callbacks — not easily scoped |
| Boilerplate to add a stage | ~15 lines: factory + state field + edge | ~20 lines: Agent + Task + context wiring |

## v2 TODOs

- [ ] Compare `Process.sequential` vs `Process.hierarchical` for the analysis crew (quality vs determinism trade-off).
- [ ] Turn on `Crew(memory=True)` for the analysis crew and measure whether cross-task memory reduces repetition in the writer output.
- [ ] Experiment with `output_pydantic` for the writer task — skip the manual JSON parse if reliability is comparable.
- [ ] Swap our Python `discover` step for a CrewAI Agent with the 6 sources as `BaseTool`s, and measure the cost/quality delta.
- [ ] Wire Langfuse trace URL back into `finish_run(langfuse_trace=...)`.
