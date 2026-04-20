# CrewAI — Framework #2

Second implementation of the shared 9-agent research workflow. Uses
CrewAI's **Flow** (deterministic orchestration) + **Crew** (agent-driven
task chains) as a hybrid — see `notes.md` §Mental model for why.

## What's here

| File | Role |
|------|------|
| `src/state.py`   | `ResearchState` pydantic model — Flow's typed blackboard |
| `src/llm.py`     | `build_llm(ProviderConfig) → crewai.LLM` via LiteLLM |
| `src/agents.py`  | 6 `Agent` factories (planner + 5 analysis roles) |
| `src/flow.py`    | `ResearchFlow` — 4 Python steps + 2 Crews |
| `src/main.py`    | Typer CLI — `run` + `eval-golden` |

Shared infra (`shared.infra`, `shared.output`, `shared.tools`,
`shared.schemas`, `shared.prompts`) is imported directly — CrewAI and
LangGraph use byte-identical ledger writes and report rendering so the
comparison is about orchestration alone.

## Running

Prereqs are the same as LangGraph (host Ollama + shared infra +
`.env`). See `../langgraph/EVAL.md` §Prerequisites.

```bash
# Build
docker compose --profile crewai build crewai

# One-off
docker compose --profile crewai run --rm crewai \
  python -m src.main run "How are multi-agent frameworks diverging in 2026?"

# Golden suite
docker compose --profile crewai run --rm crewai python -m src.main eval-golden
```

Outputs land in `eval-results/crewai/<run-id>/`.

## Flow shape

```
intake ─► plan ─► discover ─► validate ─► analyze
 (py)   (crew)    (py)        (py)     (5-agent crew)
```

- `intake`, `discover`, `validate` are pure Python — CrewAI's Task
  abstraction is LLM-oriented, so deterministic tool-calling sits outside
  the crews.
- `plan` is a 1-task, 1-agent Crew.
- `analyze` is a 5-task, 5-agent sequential Crew — this is where the
  framework earns its keep: task context flows naturally through the
  chain without manual state plumbing.

## Why a hybrid (Flow + Crew) and not one big Crew?

The spec's 9 stages mix LLM-driven decisions (planner, selector,
summarizer, comparator, writer, critic) with deterministic tool calls
(source discovery, validation). Putting the tool calls inside a Crew
would require an agent to *decide* to call the source APIs — that's a
different workflow. The hybrid keeps the 9-stage shape apples-to-apples
with LangGraph while still using CrewAI idiomatically where it fits.

See `notes.md` for the full mental-model / lifecycle / gotchas writeup.
