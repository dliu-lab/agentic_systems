"""Node functions for the 9-agent research graph.

Each node takes the current ResearchState and returns a *patch* dict.
LangGraph merges patches via the reducer rules declared on the state.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import date
from urllib.parse import urlparse

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage

from shared.prompts import (
    COMPARISON_PROMPT,
    CRITIC_PROMPT,
    PLANNER_PROMPT,
    SOURCE_SELECTION_PROMPT,
    SUMMARIZER_PROMPT,
    WRITER_PROMPT,
)
from shared.schemas import (
    Paper,
    ReportSection,
    ResearchReport,
    SourceAccessMode,
)
from shared.tools import (
    search_arxiv,
    search_doaj,
    search_hal,
    search_mdpi,
    search_paperswithcode,
    search_semantic_scholar,
)

from .state import ResearchState, Subtopic

log = logging.getLogger(__name__)

_ARXIV_ABS_RE = re.compile(r"arxiv\.org/abs/([^/?#]+)")
_DOI_RE = re.compile(r"(10\.\d{4,}/[^\s]+)")


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

async def _llm_json(llm: BaseChatModel, system: str, user: str) -> dict | list:
    """Ask the LLM for JSON. Works with Ollama (format=json via model kwargs
    when using ChatOllama), OpenAI (response_format), and others by nudging
    via the prompt and extracting the first JSON object/list."""
    resp = await llm.ainvoke([SystemMessage(content=system), HumanMessage(content=user)])
    text = resp.content if isinstance(resp.content, str) else str(resp.content)
    return _extract_json(text)


def _extract_json(text: str) -> dict | list:
    # Strip common code-fence wrappers.
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = stripped.strip("`")
        if stripped.startswith("json"):
            stripped = stripped[4:]
    # Find the first { or [ and last matching bracket
    for opener, closer in (("[", "]"), ("{", "}")):
        start = stripped.find(opener)
        end = stripped.rfind(closer)
        if start != -1 and end > start:
            try:
                return json.loads(stripped[start : end + 1])
            except json.JSONDecodeError:
                continue
    raise ValueError(f"LLM output not parsable as JSON: {text[:300]}")


def _paper_id(p: Paper) -> str:
    return (
        p.arxiv_id
        or p.doi
        or p.semantic_scholar_id
        or p.openalex_id
        or p.pubmed_id
        or (p.title[:80] if p.title else "unknown")
    )


def _dedup(papers: list[Paper]) -> list[Paper]:
    seen: set[str] = set()
    out: list[Paper] = []
    for p in papers:
        key = _paper_id(p).lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(p)
    return out


# --------------------------------------------------------------------------
# Nodes
# --------------------------------------------------------------------------

def make_source_intake_node():
    """URL canonicalization — no LLM call; pure regex + hostname lookup."""

    async def source_intake(state: ResearchState) -> dict:
        urls = state.get("ad_hoc_urls") or []
        papers: list[Paper] = []
        for url in urls:
            host = urlparse(url).netloc.lower()
            platform = "unknown"
            access_mode = SourceAccessMode.html_metadata
            arxiv_id: str | None = None
            doi: str | None = None

            if "arxiv.org" in host:
                platform = "arxiv"
                access_mode = SourceAccessMode.canonical_id
                m = _ARXIV_ABS_RE.search(url)
                if m:
                    arxiv_id = m.group(1)
            elif "semanticscholar.org" in host:
                platform = "semantic_scholar"
                access_mode = SourceAccessMode.canonical_id
            elif "doi.org" in host:
                platform = "crossref"
                access_mode = SourceAccessMode.canonical_id
                m = _DOI_RE.search(url)
                if m:
                    doi = m.group(1)
            elif "github.com" in host:
                platform = "paperswithcode"  # treat repo as companion to a paper
                access_mode = SourceAccessMode.html_metadata
            elif "scholar.google.com" in host or "researchgate.net" in host:
                platform = "google_scholar" if "google" in host else "researchgate"
                access_mode = SourceAccessMode.manual_reference
            elif url.lower().endswith(".pdf"):
                platform = "user_provided"
                access_mode = SourceAccessMode.pdf

            papers.append(
                Paper(
                    title=f"User-provided: {url}",
                    source_platform=platform,  # type: ignore[arg-type]
                    url=url,  # type: ignore[arg-type]
                    user_provided_url=url,  # type: ignore[arg-type]
                    arxiv_id=arxiv_id,
                    doi=doi,
                    access_mode=access_mode,
                    publication_date=None,
                )
            )
        return {"ad_hoc_papers": papers}

    return source_intake


def make_planner_node(llm: BaseChatModel):
    async def planner(state: ResearchState) -> dict:
        user = f"Research query:\n{state['query']}\n\nProduce subtopics as JSON."
        try:
            raw = await _llm_json(llm, PLANNER_PROMPT, user)
            if isinstance(raw, dict):
                raw = raw.get("subtopics", [])
            subtopics: list[Subtopic] = [
                {
                    "subtopic": s.get("subtopic", ""),
                    "rationale": s.get("rationale", ""),
                    "search_keywords": s.get("search_keywords", []),
                }
                for s in raw
                if s.get("subtopic")
            ]
            return {"subtopics": subtopics}
        except Exception as e:  # noqa: BLE001
            log.exception("planner failed")
            return {"subtopics": [], "errors": [f"planner: {e}"]}

    return planner


def make_source_discovery_node():
    """Run all configured tools in parallel per subtopic. Pure Python."""

    searchers = [
        ("arxiv", search_arxiv),
        ("semantic_scholar", search_semantic_scholar),
        ("doaj", search_doaj),
        ("hal", search_hal),
        ("paperswithcode", search_paperswithcode),
        ("mdpi", search_mdpi),
    ]

    async def source_discovery(state: ResearchState) -> dict:
        subtopics = state.get("subtopics") or []
        if not subtopics:
            # Fall back to using the query itself as a single "subtopic".
            subtopics = [
                {
                    "subtopic": state["query"],
                    "rationale": "fallback — planner produced no subtopics",
                    "search_keywords": [state["query"]],
                }
            ]

        queries: list[str] = []
        for s in subtopics:
            queries.extend(s["search_keywords"] or [s["subtopic"]])

        async def safe_search(name, fn, q):
            try:
                return (await fn(q, limit_=10)).papers
            except Exception as e:  # noqa: BLE001
                log.warning("%s search failed for %r: %s", name, q, e)
                return []

        tasks = [
            safe_search(name, fn, q)
            for q in queries[:12]  # cap combinatorial explosion
            for name, fn in searchers
        ]
        results = await asyncio.gather(*tasks)
        candidates = _dedup([p for batch in results for p in batch])
        return {"candidates": candidates}

    return source_discovery


def make_source_validation_node():
    """Pure-Python validation: require title, at least one author OR abstract,
    and a URL. Drops manual-reference placeholders."""

    async def source_validation(state: ResearchState) -> dict:
        candidates = state.get("candidates") or []
        validated = [
            p
            for p in candidates
            if p.title
            and str(p.url)
            and p.access_mode != SourceAccessMode.manual_reference
            and (p.abstract or p.authors or p.pdf_url)
        ]
        return {"validated": validated}

    return source_validation


def make_paper_selection_node(llm: BaseChatModel):
    async def paper_selection(state: ResearchState) -> dict:
        candidates = state.get("validated") or []
        if not candidates:
            return {"selected": []}

        # Keep the selection prompt within the Ollama context window. 30
        # candidates × ~400 chars abstract ≈ 12k tokens, which fits 16k num_ctx
        # with room for the system prompt and response. If we ever raise
        # OLLAMA_NUM_CTX, this cap can move too.
        compact = [
            {
                "id": _paper_id(p),
                "title": p.title,
                "year": p.publication_date.year if p.publication_date else None,
                "platform": p.source_platform,
                "abstract": (p.abstract or "")[:300],
            }
            for p in candidates[:30]
        ]
        user = (
            f"Research query: {state['query']}\n\n"
            f"Candidates (JSON list): {json.dumps(compact, ensure_ascii=False)}\n\n"
            "Return JSON: "
            '{"selected": [{"id": "...", "relevance_score": 0.0-1.0}]} '
            "with 6-12 entries ordered best-first."
        )

        try:
            raw = await _llm_json(llm, SOURCE_SELECTION_PROMPT, user)
            if isinstance(raw, list):
                entries = raw
            else:
                entries = raw.get("selected", [])
            by_id = {_paper_id(p): p for p in candidates}
            selected: list[Paper] = []
            for e in entries:
                p = by_id.get(e.get("id"))
                if not p:
                    continue
                selected.append(p.model_copy(update={"relevance_score": float(e.get("relevance_score", 0.5))}))
            return {"selected": selected[:12]}
        except Exception as e:  # noqa: BLE001
            log.exception("paper_selection failed")
            # Fallback: take first 8 by recency.
            fallback = sorted(
                candidates,
                key=lambda p: p.publication_date or date(1900, 1, 1),
                reverse=True,
            )[:8]
            return {"selected": fallback, "errors": [f"paper_selection: {e}"]}

    return paper_selection


def make_summarizer_node(llm: BaseChatModel):
    async def summarizer(state: ResearchState) -> dict:
        selected = state.get("selected") or []

        async def one(p: Paper) -> Paper:
            source = f"Title: {p.title}\nAbstract: {p.abstract or '(no abstract)'}"
            user = (
                f"Research query: {state['query']}\n\n"
                f"Paper (id={_paper_id(p)}):\n{source}\n\n"
                'Return JSON: {"summary": "..."}'
            )
            try:
                raw = await _llm_json(llm, SUMMARIZER_PROMPT, user)
                summary = raw.get("summary") if isinstance(raw, dict) else None
                return p.model_copy(update={"summary": summary})
            except Exception as e:  # noqa: BLE001
                log.warning("summarizer failed for %s: %s", _paper_id(p), e)
                return p

        summarized = await asyncio.gather(*(one(p) for p in selected))
        return {"summarized": list(summarized)}

    return summarizer


def make_comparison_node(llm: BaseChatModel):
    async def comparison(state: ResearchState) -> dict:
        summarized = state.get("summarized") or []
        compact = [
            {"id": _paper_id(p), "title": p.title, "summary": p.summary or p.abstract}
            for p in summarized
        ]
        user = (
            f"Research query: {state['query']}\n\n"
            f"Summarized papers: {json.dumps(compact, ensure_ascii=False)}\n\n"
            'Return JSON: {"comparison": "markdown text citing [id]s"}'
        )
        try:
            raw = await _llm_json(llm, COMPARISON_PROMPT, user)
            text = raw.get("comparison") if isinstance(raw, dict) else str(raw)
            return {"comparison": text or ""}
        except Exception as e:  # noqa: BLE001
            log.exception("comparison failed")
            return {"comparison": "", "errors": [f"comparison: {e}"]}

    return comparison


def make_writer_node(llm: BaseChatModel):
    async def writer(state: ResearchState) -> dict:
        summarized = state.get("summarized") or []
        subtopics = state.get("subtopics") or []
        comparison_text = state.get("comparison") or ""

        compact = [
            {
                "id": _paper_id(p),
                "title": p.title,
                "authors": p.authors,
                "year": p.publication_date.year if p.publication_date else None,
                "summary": p.summary or p.abstract,
                "url": str(p.url),
            }
            for p in summarized
        ]
        user = (
            f"Research query: {state['query']}\n\n"
            f"Subtopics: {json.dumps([s['subtopic'] for s in subtopics], ensure_ascii=False)}\n\n"
            f"Papers: {json.dumps(compact, ensure_ascii=False)}\n\n"
            f"Comparison synthesis: {comparison_text}\n\n"
            "Return JSON matching ResearchReport:\n"
            "{\n"
            '  "executive_summary": "...",\n'
            '  "sections": [{"heading": "...", "body_markdown": "...", "cited_paper_ids": ["..."]}],\n'
            '  "compared_findings": "...",\n'
            '  "open_questions": ["..."],\n'
            '  "confidence": 0.0-1.0\n'
            "}"
        )
        try:
            raw = await _llm_json(llm, WRITER_PROMPT, user)
            if not isinstance(raw, dict):
                raise ValueError("writer output is not an object")
            report = ResearchReport(
                query=state["query"],
                executive_summary=raw.get("executive_summary", ""),
                sections=[
                    ReportSection(
                        heading=s.get("heading", ""),
                        body_markdown=s.get("body_markdown", ""),
                        cited_paper_ids=s.get("cited_paper_ids", []),
                    )
                    for s in raw.get("sections", [])
                ],
                compared_findings=raw.get("compared_findings", comparison_text),
                open_questions=raw.get("open_questions", []),
                sources=summarized,
                confidence=raw.get("confidence"),
            )
            return {"report": report}
        except Exception as e:  # noqa: BLE001
            log.exception("writer failed")
            # Minimal fallback report so the run still produces output.
            fallback = ResearchReport(
                query=state["query"],
                executive_summary="(writer failed; see run.json errors)",
                sections=[],
                compared_findings=comparison_text,
                open_questions=[],
                sources=summarized,
                confidence=0.0,
            )
            return {"report": fallback, "errors": [f"writer: {e}"]}

    return writer


def make_critic_node(llm: BaseChatModel):
    async def critic(state: ResearchState) -> dict:
        report = state.get("report")
        if not report:
            return {"critique": None}
        user = (
            f"Research report JSON: {report.model_dump_json()[:15000]}\n\n"
            "Return JSON: {\"critique\": \"bullet-list markdown\"}"
        )
        try:
            raw = await _llm_json(llm, CRITIC_PROMPT, user)
            text = raw.get("critique") if isinstance(raw, dict) else str(raw)
            return {"critique": text}
        except Exception as e:  # noqa: BLE001
            log.warning("critic failed: %s", e)
            return {"critique": None}

    return critic
