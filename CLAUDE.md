# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository status

This is a fresh repo, **pre-scaffold**. Only `README.md` (the full spec) and `docs/research-source-notes.md` exist today — no source, no package manifests, no Docker setup. `README.md` describes the *target* state, not the current state. Always re-check which pieces actually exist before recommending commands or imports.

First milestone (from `README.md` §First Milestone): shared scaffold → `.env.example` → root `docker-compose.yml` with profiles → shared host-Ollama provider config → LangGraph baseline. Later frameworks mirror the LangGraph pattern.

## What this project is

A side-by-side comparison lab for 8 agentic AI frameworks — **LangGraph, CrewAI, LlamaIndex, Pydantic AI, Microsoft Agent Framework, Agno, OpenAI Agents SDK**, and **Amazon Bedrock Agents** (study-only) — each implementing the same 9-agent research workflow:

```
planner → source intake → source discovery → source validation
       → paper selection → summarizer → comparison → report writer
       → (optional) critic/evaluator
```

The point is comparing architecture, orchestration, tool use, memory, provider integration, Docker execution, observability, and production readiness across frameworks — not shipping any single one.

For per-source access methods and priorities, read `docs/research-source-notes.md` (P0 = arXiv, Semantic Scholar, ad hoc URLs; P4 = Google Scholar, ResearchGate — manual only, no scraping).

## Target layout

```
frameworks/<name>/   # self-contained: Dockerfile, src/, tests/, .env.example, notes.md, README.md
shared/              # providers/, tools/, schemas/, prompts/, evals/, datasets/ — reused across frameworks
docs/                # architecture.md, framework-comparison.md, architecture-comparison.md,
                     # model-provider-notes.md, research-source-notes.md, bedrock-study-notes.md
eval-results/
docker-compose.yml   # profiles (one per framework) — never runs all at once
.env.example
```

## Spec constraints that are easy to violate

Hold the line on these; the "obvious" choice is often wrong:

- **Ollama runs on the host, not in a container.** Framework containers must call `http://<HOST_LOCAL_IP>:11434`. Do *not* use `localhost` (means the container itself), a Docker service name, or the default bridge IP. `host.docker.internal` is tolerated as an override but is not the documented default.
- **Host Ollama must bind `0.0.0.0`.** `OLLAMA_HOST=0.0.0.0:11434 ollama serve` — otherwise containers cannot reach it through the host's LAN IP.
- **Never pull Ollama models from inside Docker.** The host owns the model store. A container that auto-pulls on startup violates the spec.
- **One framework per `docker compose --profile <name> up --build`.** Profiles (not services) gate per-framework execution; compose must not force every framework to start simultaneously. Shared infrastructure (DB, vector store, cache) is fine, but shared *app* services are not.
- **Ad hoc user URLs do not override site access rules.** A user-supplied Google Scholar or ResearchGate link is stored as `manual_reference` and resolved through allowed sources (DOI, arXiv, Semantic Scholar, DOAJ, HAL, Papers with Code, publisher metadata). Details in `docs/research-source-notes.md`.
- **Bedrock is a study/reference track.** No live AWS testing, no AWS account required. The folder holds example agent definitions, action group schemas, Lambda handler code, IAM notes, and deployment notes — not working integrations.
- **Default provider `ollama`, default model `gemma4:31b-it-bf16`** — both must be overridable via `MODEL_PROVIDER` / `OLLAMA_MODEL`. Other providers (OpenAI, Anthropic, Gemini, Azure OpenAI, Bedrock, OpenRouter, Groq, Together) are opt-in behind config, not assumed.
- **Use a common provider abstraction in `shared/providers/` where possible.** If a framework forces its own provider shape, document the divergence in that framework's `notes.md` rather than forking the abstraction.
- **LangGraph is the reference implementation.** Build it first; decisions about shared schemas, tool interfaces, and workflow decomposition made there set the pattern for the other 7.

## Non-goals (from `README.md`)

1. Not a production SaaS at this stage.
2. No required paid APIs.
3. No required AWS account.
4. No scraping that violates source ToS.
5. No polished UI before core local workflows, architecture, notes, and comparisons are working.

## Commands

None exist yet — no package manifests, no test runner, no compose file. The README specifies the *target* command shape once scaffolded:

```bash
# One framework at a time, via profiles:
docker compose --profile langgraph up --build

# Run a research task inside a framework container:
docker compose run langgraph python -m src.main "Compare recent multi-agent orchestration frameworks"
```

When adding a framework, add its profile to `docker-compose.yml` and document its own run/test commands in `frameworks/<name>/README.md` and `notes.md` (per-framework deliverables are enumerated in `README.md` §Per-Framework Deliverables).

## Evaluation and comparison deliverables

The project is only "done" when the cross-framework documents exist:

- `docs/framework-comparison.md` — scored across `ease_of_setup`, `local_ollama_support`, `quality_of_agent_abstractions`, `multi_agent_orchestration_style`, `tool_use_ergonomics`, `state_and_memory_support`, `structured_output_support`, `observability_and_tracing`, `error_handling`, `testability`, `docker_local_development_experience`, `production_readiness`, `documentation_quality`, `learning_value`.
- `docs/architecture-comparison.md` — 17-section architecture comparison (see `README.md` §Architecture Comparison for the full outline).
- Per-framework `notes.md` — `core_concepts`, `mental_model`, `agent_lifecycle`, `multi_agent_design_pattern`, `tool_calling`, `memory_and_state`, `rag_research_integration`, `local_model_support`, `docker_setup`, `common_pitfalls`, `best_use_cases`, `comparison_with_other_frameworks`.
