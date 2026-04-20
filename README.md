# Multi-Agent Systems Framework Comparison Lab

This repository is a practical learning lab for designing, building, running, and comparing multi-agent AI systems end to end.

The goal is to implement the same reference use case across multiple popular agentic AI frameworks so the differences in architecture, orchestration, tool use, memory, model-provider integration, local Docker execution, observability, and production readiness are easy to compare.

## Primary Objective

Build a multi-agent AI research system that can gather, analyze, summarize, and compare up-to-date AI research from free-access academic and technical sources.

Each framework implementation should live in its own dedicated folder and should follow a similar architecture where practical. Implementations should be runnable locally with Docker Compose profiles, using the host machine's Ollama installation as the default model provider.

## Frameworks To Compare

Create separate implementations for the following frameworks:

| Framework | Folder | Focus |
| --- | --- | --- |
| LangGraph | `frameworks/langgraph/` | Graph-based, stateful agent orchestration and explicit workflow control |
| CrewAI | `frameworks/crewai/` | Role-based agent collaboration with crews, tasks, and processes |
| LlamaIndex | `frameworks/llamaindex/` | Research, retrieval, document-grounded agents, and workflows |
| Pydantic AI | `frameworks/pydantic-ai/` | Typed, production-oriented agent design with structured outputs and validation |
| Microsoft Agent Framework | `frameworks/microsoft-agent-framework/` | Enterprise workflow and agent orchestration, including AutoGen and Semantic Kernel successor concepts |
| Agno | `frameworks/agno/` | Multi-agent teams, workflows, memory, knowledge, and local agent runtime concepts |
| OpenAI Agents SDK | `frameworks/openai-agents-sdk/` | Handoffs, tools, tracing, and model-native agent patterns |
| Amazon Bedrock Agents | `frameworks/bedrock-agents/` | Managed agent platform study track with example code and notes only |

The final framework list can be adjusted if a framework becomes deprecated, unavailable, or difficult to run locally. Any changes should be documented in `docs/framework-comparison.md`.

## Reference Use Case

Each framework should implement the same AI research workflow.

Example user input:

```text
Research a current topic in AI:
"Compare recent approaches to multi-agent orchestration in LLM systems."
```

Expected workflow:

1. A planner agent breaks the research request into subtopics.
2. A source intake agent accepts optional ad hoc research source URLs provided by the user.
3. A source discovery agent searches configured free-access academic and technical sources.
4. A source validation agent checks whether each configured or ad hoc source can be accessed through an API, metadata endpoint, known parser, or compliant page fetch.
5. A paper selection agent ranks and filters relevant papers or resources.
6. A summarizer agent extracts key ideas, methods, limitations, and claims.
7. A comparison agent compares findings across sources.
8. A report writer agent produces a structured research brief.
9. An optional critic or evaluator agent checks for missing citations, weak claims, and hallucination risk.

## Research Sources

The system should prioritize free-access research platforms that work without paid API keys or account registration.

Primary configured sources (no API key required):

1. https://arxiv.org/ — official API
2. https://www.semanticscholar.org/ — public REST API (optional key for higher rate limits; works without)
3. https://doaj.org/ — public API, OAI-PMH, CSV dumps
4. https://hal.science/ — public HAL search API
5. https://paperswithcode.com/ — public data dumps and GitHub mirror
6. https://www.mdpi.com/ — access via Crossref / DOAJ / Semantic Scholar metadata rather than direct scraping

Manual-reference-only sources (stored but not automated):

- https://scholar.google.com/ — manual reference only
- https://www.researchgate.net/ — manual reference only
- https://citeseerx.ist.psu.edu/ — manual reference only
- http://www.arxiv-sanity.com/ — manual reference only
- https://openai.com/research/ — curated seed list only

Sources that require paid or gated API keys (e.g. IEEE Xplore) are excluded from the automated pipeline. If a user supplies a URL from a gated source, it is stored as `manual_reference` and the workflow attempts to resolve the underlying paper through an allowed no-key source (DOI, arXiv, Semantic Scholar, DOAJ, HAL).

For per-source access methods, authentication details, and priorities, see `docs/research-source-notes.md`.

The workflow must also accept ad hoc research source URLs supplied by the user at runtime. These URLs may point to papers, PDFs, documentation, blog posts, GitHub repositories, dataset pages, benchmark pages, or other research material. User-provided URLs should be validated, normalized, and processed through the safest available method:

1. Known API or metadata endpoint.
2. DOI, arXiv ID, Semantic Scholar record, GitHub repository metadata, or other canonical identifier.
3. Direct PDF or structured document parser.
4. HTML metadata extraction from the provided URL when allowed.
5. Manual-reference mode if the site blocks automation, requires login, shows CAPTCHA, or has unclear terms.

Ad hoc URLs should not override source-access rules. If a user provides a URL from a restricted source such as Google Scholar or ResearchGate, store the URL as a manual reference and try to resolve the underlying paper through allowed sources such as DOI, arXiv, Semantic Scholar, DOAJ, HAL, publisher metadata, or Papers with Code.

Each implementation should capture source metadata where possible:

```text
title
authors
publication_date
source_platform
url
user_provided_url
canonical_url
abstract
citation_information
pdf_url
code_url
dataset_url
summary
relevance_score
```

## Model Provider Requirements

Ollama is the default model provider.

The project should use the host machine's locally installed Ollama service and locally installed models. Do not download, store, or run Ollama models inside framework Docker containers by default.

Framework containers must connect to Ollama through the host machine's local network address, not through a Docker-internal Ollama service. In other words, Ollama is external infrastructure from the container's point of view.

Default model:

```text
gemma4:31b-it-bf16
```

The model name must be configurable because local model availability may differ.

Required default provider:

```text
OLLAMA
```

Optional providers should be included behind configuration where practical:

```text
OpenAI
Anthropic
Google Gemini
Azure OpenAI
AWS Bedrock
OpenRouter
Groq
Together AI
```

Use a common provider abstraction where possible. If a framework requires its own provider configuration, document the difference in that framework's notes.

Example environment variables:

```env
MODEL_PROVIDER=ollama
OLLAMA_BASE_URL=http://<HOST_LOCAL_IP>:11434
OLLAMA_MODEL=gemma4:31b-it-bf16

OPENAI_API_KEY=
ANTHROPIC_API_KEY=
GOOGLE_API_KEY=
AZURE_OPENAI_API_KEY=
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
OPENROUTER_API_KEY=
GROQ_API_KEY=
TOGETHER_API_KEY=
```

## Docker And Ollama Requirements

Use Docker Compose for local framework execution, but do not run all framework implementations at the same time by default.

Use Docker Compose profiles so each framework can be built and run independently:

```bash
docker compose --profile langgraph up --build
docker compose --profile crewai up --build
docker compose --profile llamaindex up --build
```

Ollama should run on the host machine, not inside Docker.

Each framework container should call the host Ollama API using the host machine's local IP address:

```text
http://<HOST_LOCAL_IP>:11434
```

Example:

```env
OLLAMA_BASE_URL=http://192.168.1.50:11434
```

Do not configure framework containers to call an Ollama container name, Docker bridge IP, or `localhost` for Ollama. From inside a container, `localhost` means the container itself, not the host machine.

Before running any framework, start Ollama locally:

```bash
ollama serve
```

If Ollama is only listening on `127.0.0.1`, containers will not be able to reach it through the host local IP. Configure Ollama on the host so it listens on an address reachable from Docker, for example:

```bash
OLLAMA_HOST=0.0.0.0:11434 ollama serve
```

Use firewall settings to restrict access if the host is on a shared network.

Confirm the model is available:

```bash
ollama list
```

If the default model is missing, either pull it manually on the host:

```bash
ollama pull gemma4:31b-it-bf16
```

or override the model in `.env`:

```env
OLLAMA_MODEL=llama3.1:8b
```

No framework implementation should automatically pull Ollama models inside Docker unless explicitly configured to do so.

Optional Docker Desktop shortcut:

On Docker Desktop for macOS or Windows, `host.docker.internal` may also resolve to the host machine from inside containers. This is acceptable as a convenience override, but the preferred documented configuration for this project is the host machine's local IP address.

For Linux compatibility, if `host.docker.internal` is used as an override, it may require extra Docker configuration:

```yaml
extra_hosts:
  - "host.docker.internal:host-gateway"
```

## Repository Structure

Target repository structure:

```text
.
├── README.md
├── docker-compose.yml          # profiles: langgraph, crewai, llamaindex, pydantic-ai,
│                               #           microsoft-agent-framework, agno, openai-agents-sdk
│                               # always-on services: qdrant, postgres, langfuse
├── .env.example
├── pyproject.toml              # workspace root (ruff/mypy config, dev tools)
├── shared/
│   ├── providers/              # ProviderConfig, env loading, cost metadata
│   ├── tools/                  # per-source async tool modules + _cache.py + _rate_limit.py
│   ├── schemas/                # pydantic models for paper metadata, report structure, run.json
│   ├── prompts/                # canonical agent prompts reused across frameworks
│   ├── evals/                  # judge.py + rubric
│   └── datasets/               # golden_queries.json
├── frameworks/
│   ├── langgraph/              # reference implementation — build first
│   ├── crewai/
│   ├── llamaindex/
│   ├── pydantic-ai/
│   ├── microsoft-agent-framework/
│   ├── agno/
│   ├── openai-agents-sdk/
│   └── bedrock-agents/         # study/code-reference only
├── docs/
│   ├── architecture.md
│   ├── architecture-comparison.md
│   ├── framework-comparison.md
│   ├── model-provider-notes.md
│   ├── research-source-notes.md
│   └── bedrock-study-notes.md
└── eval-results/
    └── <framework>/<run-id>/   # report.md, run.json
```

## Shared Baselines

Every framework implementation must use the same baselines below so the comparison measures the framework, not the surrounding infrastructure.

### Language and tooling

- Python 3.11+ for every framework implementation.
- `uv` + `pyproject.toml` for dependency management in every framework folder. Lockfile (`uv.lock`) committed. Framework Dockerfiles install with `uv sync --frozen`.
- Each framework folder pins exact package versions in `pyproject.toml`. Document the versions in that framework's `notes.md` so the comparison remains reproducible as frameworks evolve.

### Provider configuration

- `shared/providers/config.py` exposes a `ProviderConfig` dataclass loaded from env: `provider`, `model`, `base_url`, `api_key`, `temperature`, `max_tokens`.
- Each framework provides a thin adapter `frameworks/<name>/src/llm.py` exposing `build_llm(config: ProviderConfig) -> NativeLLM`, returning the framework's own native LLM object (e.g. `ChatOllama`, `crewai.LLM`, Pydantic AI `Model`).
- There is no attempt to abstract across native LLM classes — the framework's native object is kept so native features (streaming, tool schemas, structured output) remain in play and can be compared.

### Research tools

- `shared/tools/<source>.py` — one module per configured source. Each module exports async functions with a common return shape matching the metadata schema defined in §Research Sources (title, authors, publication_date, source_platform, url, canonical_url, abstract, citation_information, pdf_url, code_url, dataset_url, summary, relevance_score).
- Every framework imports these modules directly. No framework reimplements an arXiv or Semantic Scholar client.
- `shared/tools/_cache.py` — filesystem cache for source responses, keyed by canonicalized URL + query. All tool modules go through the cache. Default TTL 24 hours, overridable.
- `shared/tools/_rate_limit.py` — per-source polite-rate delays (arXiv: 3s minimum between requests, Semantic Scholar: honor documented limits).

### Vector store and workflow state

- **Qdrant** as the shared vector store, runs as its own Docker Compose service reused across framework profiles.
- **Postgres** as the shared workflow-state store (agent memory, run history), also a shared Compose service.
- Each framework integrates with its native memory / state APIs on top of these shared backends.

### Tracing, observability, and cost

- **Langfuse** self-hosted via Docker Compose as the shared OTel-compatible tracing backend. Every framework ships traces to the same Langfuse project.
- Langfuse captures prompt/completion tokens and model cost natively — no separate cost tracker needed. Cost for paid-provider runs is visible in the Langfuse UI per trace, session, and model. For local Ollama runs, Langfuse still tracks token volume and latency for efficiency comparison.
- Framework-native tracing (LangSmith, CrewAI telemetry, etc.) may still be used and is compared qualitatively, but Langfuse is the shared quantitative baseline.

### Output format

- Every run produces two files in `eval-results/<framework>/<run-id>/`:
  - `report.md` — human-readable research brief.
  - `run.json` — structured metadata (query, sources consumed, agent trace summary, timing, token counts, Langfuse trace URL).

### Evaluation

- `shared/datasets/golden_queries.json` — 3–5 canonical research queries used to benchmark every framework.
- `shared/evals/judge.py` — LLM-as-judge implementation with a shared rubric (source_coverage, claim_grounding, structure_adherence, factual_consistency). Defaults to a local Ollama judge; can opt into a GPT-4o judge with `EVAL_JUDGE=openai`.
- `make eval PROFILE=<framework>` runs the golden queries for that framework and writes scored outputs to `eval-results/<framework>/<date>/`.

### Human-in-the-loop

- Baseline workflow is **fully autonomous** — no blocking checkpoints.
- Each framework may implement HITL as an opt-in extension (e.g. a planner-approval checkpoint, a source-approval checkpoint) and must document the design in its `notes.md`. HITL quality is compared across frameworks in `docs/framework-comparison.md` under `human_in_the_loop_support`.

## Per-Framework Deliverables

Each framework folder should contain:

```text
README.md
Dockerfile
docker-compose.override.yml if needed
.env.example
src/
tests/
notes.md
```

Each framework implementation should document:

1. How to install and run locally.
2. How agents are defined.
3. How tools are registered.
4. How agent communication works.
5. How state and memory are handled.
6. How model providers are configured.
7. How to run the research workflow.
8. Strengths and weaknesses of the framework.
9. Issues encountered during implementation.
10. Screenshots or sample outputs if useful.
11. Exact pinned package versions in `pyproject.toml` and `uv.lock`.
12. A `build_llm(config)` adapter in `frameworks/<name>/src/llm.py` bridging `shared/providers/config.py` to the framework's native LLM class.
13. Integration with shared Qdrant (vector store), shared Postgres (workflow state), and shared Langfuse (tracing) services.
14. Golden-query run output committed under `eval-results/<framework>/<latest>/`.

## Local Execution

Run one framework at a time by selecting a Docker Compose profile:

```bash
docker compose --profile langgraph up --build
```

Run a sample research task with a framework-specific command documented in that framework's README.

Target command style:

```bash
docker compose run langgraph python -m src.main "Compare recent multi-agent orchestration frameworks"
```

Framework services should reuse shared infrastructure where useful, such as a local database, vector database, or cache. Shared infrastructure must not force every framework application service to run at the same time.

## Evaluation Criteria

Compare frameworks using the same evaluation dimensions:

```text
ease_of_setup
local_ollama_support
quality_of_agent_abstractions
multi_agent_orchestration_style
tool_use_ergonomics
state_and_memory_support
structured_output_support
observability_and_tracing
error_handling
testability
docker_local_development_experience
production_readiness
documentation_quality
learning_value
```

Produce the comparison in:

```text
docs/framework-comparison.md
```

## Architecture Comparison

At the end of the project, add a detailed architecture comparison across all implemented frameworks.

Create:

```text
docs/architecture-comparison.md
```

This document should compare how each framework approaches multi-agent system design.

Include the following sections:

1. High-level architecture summary
2. Agent abstraction comparison
3. Orchestration model comparison
4. Control-flow model comparison
5. State and memory comparison
6. Tool-use comparison
7. RAG and research-source integration comparison
8. Model-provider integration comparison
9. Structured-output support comparison
10. Observability and tracing comparison
11. Error handling and retry comparison
12. Human-in-the-loop support comparison
13. Local Docker development comparison
14. Production deployment comparison
15. Managed platform vs local framework comparison
16. Recommended use cases by framework
17. Final lessons learned

The comparison should include a table like this:

| Framework | Architecture Style | Best For | Main Tradeoff |
| --- | --- | --- | --- |
| LangGraph | Explicit graph/state machine | Complex controllable workflows | More orchestration code |
| CrewAI | Role/task/team abstraction | Fast multi-agent prototyping | Less low-level control |
| LlamaIndex | Data/RAG-centric workflows | Research and document-heavy agents | Best when knowledge retrieval is central |
| Pydantic AI | Typed agent applications | Production Python apps with validation | Less opinionated orchestration |
| Microsoft Agent Framework | Enterprise workflow and agent orchestration | Microsoft/Azure-oriented systems | Newer ecosystem, preview status may change |
| Agno | Agent/team/workflow runtime | Full-stack agent runtime experiments | Extra platform concepts to learn |
| OpenAI Agents SDK | Model-native agents, handoffs, tracing | OpenAI-first agent systems | Less provider-neutral |
| Amazon Bedrock Agents | Managed agent platform | AWS-native managed agents | Requires AWS and less local control |

Also include an architecture diagram or text diagram for each local framework:

```text
User Request
  -> Planner / Supervisor
  -> Specialist Agents
  -> Tools / Research Sources
  -> Memory / State
  -> Report Output
```

For Bedrock, compare it separately as a managed-agent-platform architecture:

```text
User Request
  -> Bedrock Agent / Supervisor Agent
  -> Foundation Model
  -> Action Groups
  -> Lambda / APIs
  -> Knowledge Bases
  -> Guardrails
  -> Trace / Monitoring
  -> Response
```

## Bedrock-Specific Requirements

The Bedrock implementation is a study and code-reference track only — its purpose is to document how a managed agent platform differs structurally from the local open-source frameworks. No live AWS testing, no AWS account required, no running services.

Do not require live AWS testing.

The `frameworks/bedrock-agents/` folder should include:

1. Example Bedrock Agent definitions.
2. Example action group schemas.
3. Example Lambda handler code for agent tools.
4. Example knowledge base configuration notes.
5. Example multi-agent collaboration design.
6. Security and IAM notes.
7. Deployment notes.
8. A clear explanation of how Bedrock differs from local open-source frameworks.

The Bedrock notes should explain Bedrock as a managed agent platform, including:

```text
managed_orchestration
foundation_model_selection
action_groups
knowledge_bases
guardrails
memory
agent_collaboration
tracing
deployment_model
aws_service_integration
limitations_without_an_aws_account
```

## Testing Requirements

For local frameworks, include basic tests where feasible:

1. Unit tests for research source tools.
2. Unit tests for provider configuration.
3. Schema validation tests for structured outputs.
4. Smoke tests for running a simple agent workflow.
5. Optional evaluation tests comparing generated reports.

Evaluation harness (applies to all local frameworks):

- Golden queries live in `shared/datasets/golden_queries.json` — 3–5 canonical research queries with expected structural properties (not expected exact text).
- LLM-as-judge scoring via `shared/evals/judge.py` on dimensions: `source_coverage`, `claim_grounding`, `structure_adherence`, `factual_consistency`.
- Default judge: local Ollama. Optional judge: GPT-4o via `EVAL_JUDGE=openai`.
- Results written to `eval-results/<framework>/<date>/` and summarized in `docs/framework-comparison.md`.

Live Bedrock testing is not required.

## Study Notes

For each framework, write study notes covering:

```text
core_concepts
mental_model
agent_lifecycle
multi_agent_design_pattern
tool_calling
memory_and_state
rag_research_integration
local_model_support
docker_setup
common_pitfalls
best_use_cases
comparison_with_other_frameworks
```

## Non-Goals

This project should not:

1. Build a production SaaS application at this stage.
2. Require paid APIs.
3. Require an AWS account.
4. Scrape websites in ways that violate terms of service.
5. Optimize for a polished UI before the core local workflows, architecture, notes, and comparisons are working.

## Final Outcome

By the end of the project, this repository should serve as a practical learning lab for designing and building multi-agent systems end to end.

It should allow the user to:

1. Run the same AI research workflow across multiple frameworks.
2. Understand the architecture and developer experience of each framework.
3. Compare local open-source agent frameworks with managed platforms like Amazon Bedrock Agents.
4. Learn how to design agent roles, tools, memory, state, orchestration, evaluation, and model-provider abstraction.
5. Build a foundation for future production-grade agentic systems.

The project should help explain:

```text
how each framework structures agents
how agents communicate
how orchestration is represented
how state flows through the system
how tools are called
how model providers are configured
how RAG and research tools are integrated
how local Docker execution works with host Ollama
how local frameworks differ from managed platforms like Bedrock
which architecture is best suited for which type of agentic system
```

## Implementation Plan

Start with a minimal but consistent baseline implementation for each framework before adding advanced features.

Recommended build order:

1. Shared schemas, prompts, provider config, and research tool interfaces.
2. Root Docker Compose profiles.
3. LangGraph implementation.
4. CrewAI implementation.
5. LlamaIndex implementation.
6. Pydantic AI implementation.
7. Agno implementation.
8. Microsoft Agent Framework implementation.
9. OpenAI Agents SDK implementation.
10. Bedrock Agents study implementation.
11. Framework comparison documentation.
12. Architecture comparison documentation.

## First Milestone

The first useful milestone is:

1. Create the shared project scaffold (`shared/`, `frameworks/`, `docs/`, `eval-results/`).
2. Add `.env.example` and workspace-root `pyproject.toml` (ruff, mypy, dev tooling).
3. Add root `docker-compose.yml` with per-framework profiles plus always-on shared services: Qdrant, Postgres, Langfuse.
4. Implement `shared/providers/config.py`, `shared/tools/{arxiv,semantic_scholar,doaj,hal,paperswithcode,mdpi}.py`, `shared/tools/_cache.py`, `shared/schemas/`, and one canonical prompt set under `shared/prompts/`.
5. Implement the LangGraph baseline research workflow, wired to shared tools, Qdrant, Postgres, and Langfuse, producing `report.md` + `run.json`.
6. Add `shared/datasets/golden_queries.json` and `shared/evals/judge.py`, run the golden queries against LangGraph, and commit the first `eval-results/langgraph/<date>/`.
7. Use the LangGraph implementation as the reference pattern for the remaining frameworks.
