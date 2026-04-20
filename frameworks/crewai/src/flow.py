"""CrewAI `Flow` orchestrating the 9-stage research workflow.

The workflow splits into 4 Python steps and 2 Crews:

    intake (Python)
      ↓
    plan   ——  Crew[planner]          (1 agent, 1 task)
      ↓
    discover (Python)                   fan-out: 6 sources × subtopics
      ↓
    validate (Python)                   filter
      ↓
    analyze ——  Crew[selector, summarizer,
                     comparator, writer, critic]
                                        (5 agents, 5 sequential tasks)

This layout is deliberate: CrewAI's Task abstraction is LLM-shaped, so
deterministic tool-calling (source fetch, regex validation) sits outside
the crews as Python steps. The 5-agent analysis crew is where CrewAI
shines — sequential tasks with shared context flowing through.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import date
from urllib.parse import urlparse

from crewai import LLM, Crew, Process, Task
from crewai.flow.flow import Flow, listen, start

from shared.schemas import Paper, ReportSection, ResearchReport, SourceAccessMode
from shared.tools import (
    search_arxiv,
    search_doaj,
    search_hal,
    search_mdpi,
    search_paperswithcode,
    search_semantic_scholar,
)

from .agents import (
    make_comparator,
    make_critic,
    make_paper_selector,
    make_planner,
    make_summarizer,
    make_writer,
)
from .state import ResearchState, Subtopic

log = logging.getLogger(__name__)

_ARXIV_ABS_RE = re.compile(r"arxiv\.org/abs/([^/?#]+)")
_DOI_RE = re.compile(r"(10\.\d{4,}/[^\s]+)")


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def _extract_json(text: str) -> dict | list:
    """Pull the first JSON object/array out of an LLM response — LLMs love
    wrapping JSON in code fences or chit-chat even when asked not to."""
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = stripped.strip("`")
        if stripped.startswith("json"):
            stripped = stripped[4:]
    for opener, closer in (("[", "]"), ("{", "}")):
        start_idx = stripped.find(opener)
        end_idx = stripped.rfind(closer)
        if start_idx != -1 and end_idx > start_idx:
            try:
                return json.loads(stripped[start_idx : end_idx + 1])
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
# Flow
# --------------------------------------------------------------------------

class ResearchFlow(Flow[ResearchState]):
    """Glue between deterministic Python steps and CrewAI Crews."""

    def __init__(self, llm: LLM):
        super().__init__()
        self._llm = llm

    # ------------- Step 1: source intake (pure Python) -------------
    @start()
    def intake(self) -> None:
        urls = self.state.ad_hoc_urls or []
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
                platform = "paperswithcode"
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
        self.state.ad_hoc_papers = papers

    # ------------- Step 2: planner (Crew, 1 agent) -------------
    @listen(intake)
    def plan(self) -> None:
        planner = make_planner(self._llm)
        task = Task(
            description=(
                f"Research query:\n{self.state.query}\n\n"
                "Decompose this query into 3-6 subtopics. For each subtopic, "
                "provide a rationale and 2-4 search keyword variants.\n\n"
                "Return ONLY JSON, no prose, matching this shape:\n"
                '{"subtopics": [{"subtopic": "...", "rationale": "...", '
                '"search_keywords": ["...", "..."]}]}'
            ),
            expected_output=(
                "A JSON object with a `subtopics` array of 3-6 items, each "
                "with `subtopic`, `rationale`, and `search_keywords` fields."
            ),
            agent=planner,
        )
        crew = Crew(agents=[planner], tasks=[task], process=Process.sequential, verbose=False)
        try:
            result = crew.kickoff()
            raw = _extract_json(str(result))
            entries = raw.get("subtopics", []) if isinstance(raw, dict) else raw
            self.state.subtopics = [
                Subtopic(
                    subtopic=s.get("subtopic", ""),
                    rationale=s.get("rationale", ""),
                    search_keywords=s.get("search_keywords", []),
                )
                for s in entries
                if s.get("subtopic")
            ]
        except Exception as e:  # noqa: BLE001
            log.exception("planner crew failed")
            self.state.errors.append(f"planner: {e}")
            self.state.subtopics = []

    # ------------- Step 3: source discovery (Python) -------------
    @listen(plan)
    def discover(self) -> None:
        subtopics = self.state.subtopics or [
            Subtopic(
                subtopic=self.state.query,
                rationale="fallback — planner produced no subtopics",
                search_keywords=[self.state.query],
            )
        ]

        queries: list[str] = []
        for s in subtopics:
            queries.extend(s.search_keywords or [s.subtopic])

        searchers = [
            ("arxiv", search_arxiv),
            ("semantic_scholar", search_semantic_scholar),
            ("doaj", search_doaj),
            ("hal", search_hal),
            ("paperswithcode", search_paperswithcode),
            ("mdpi", search_mdpi),
        ]

        async def safe_search(name: str, fn, q: str) -> list[Paper]:
            try:
                return (await fn(q, limit_=10)).papers
            except Exception as e:  # noqa: BLE001
                log.warning("%s search failed for %r: %s", name, q, e)
                return []

        async def run_all() -> list[Paper]:
            tasks = [
                safe_search(name, fn, q)
                for q in queries[:12]
                for name, fn in searchers
            ]
            results = await asyncio.gather(*tasks)
            return [p for batch in results for p in batch]

        self.state.candidates = _dedup(asyncio.run(run_all()))

    # ------------- Step 4: validation (Python) -------------
    @listen(discover)
    def validate(self) -> None:
        self.state.validated = [
            p
            for p in self.state.candidates
            if p.title
            and str(p.url)
            and p.access_mode != SourceAccessMode.manual_reference
            and (p.abstract or p.authors or p.pdf_url)
        ]

    # ------------- Step 5: analysis (Crew, 5 agents sequential) -------------
    @listen(validate)
    def analyze(self) -> None:
        candidates = self.state.validated
        if not candidates:
            log.warning("no validated candidates — skipping analysis crew")
            self.state.report = ResearchReport(
                query=self.state.query,
                executive_summary="(no sources found)",
                sections=[],
                compared_findings="",
                open_questions=[],
                sources=[],
                confidence=0.0,
            )
            return

        # Compact projection fed to the selector.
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
        by_id = {_paper_id(p): p for p in candidates}

        selector = make_paper_selector(self._llm)
        summarizer = make_summarizer(self._llm)
        comparator = make_comparator(self._llm)
        writer = make_writer(self._llm)
        critic = make_critic(self._llm)

        t_select = Task(
            description=(
                f"Research query: {self.state.query}\n\n"
                f"Candidate papers (JSON): {json.dumps(compact, ensure_ascii=False)}\n\n"
                "Select the 6-12 MOST relevant candidates ordered best-first. "
                'Return ONLY JSON: {"selected": [{"id": "...", "relevance_score": 0.0-1.0}]}'
            ),
            expected_output="JSON with a `selected` list of 6-12 {id, relevance_score} entries.",
            agent=selector,
        )

        t_summarize = Task(
            description=(
                f"Research query: {self.state.query}\n\n"
                "For each paper identified by the prior task's selection, write a focused "
                "4-6 sentence summary tied to the research query. "
                "If the abstract is missing, summarize from title and context alone and mark uncertainty.\n\n"
                'Return ONLY JSON: {"summaries": [{"id": "...", "summary": "..."}]}'
            ),
            expected_output="JSON with a `summaries` list of {id, summary} entries.",
            agent=summarizer,
            context=[t_select],
        )

        t_compare = Task(
            description=(
                f"Research query: {self.state.query}\n\n"
                "Synthesize the summaries produced upstream: identify agreements, "
                "disagreements, complementary results, and remaining gaps. Cite `[id]`.\n\n"
                'Return ONLY JSON: {"comparison": "<markdown text>"}'
            ),
            expected_output="JSON with a `comparison` markdown string citing paper ids in backticks.",
            agent=comparator,
            context=[t_summarize],
        )

        t_write = Task(
            description=(
                f"Research query: {self.state.query}\n\n"
                "Using the upstream summaries and comparison, write the final structured "
                "research report.\n\n"
                "Return ONLY JSON matching:\n"
                "{\n"
                '  "executive_summary": "...",\n'
                '  "sections": [{"heading": "...", "body_markdown": "...", "cited_paper_ids": ["..."]}],\n'
                '  "compared_findings": "...",\n'
                '  "open_questions": ["..."],\n'
                '  "confidence": 0.0-1.0\n'
                "}"
            ),
            expected_output="JSON matching the ResearchReport shape.",
            agent=writer,
            context=[t_summarize, t_compare],
        )

        t_critic = Task(
            description=(
                "Review the report produced upstream. Flag factual, structural, "
                "or sourcing issues in 3-6 bullet points.\n\n"
                'Return ONLY JSON: {"critique": "<markdown bullet list>"}'
            ),
            expected_output="JSON with a `critique` markdown string.",
            agent=critic,
            context=[t_write],
        )

        crew = Crew(
            agents=[selector, summarizer, comparator, writer, critic],
            tasks=[t_select, t_summarize, t_compare, t_write, t_critic],
            process=Process.sequential,
            verbose=False,
        )

        try:
            crew.kickoff()
        except Exception as e:  # noqa: BLE001
            log.exception("analysis crew failed")
            self.state.errors.append(f"analysis crew: {e}")
            return

        # Task outputs are attached to the task objects after kickoff.
        # Parse each task's raw output.
        try:
            sel_raw = _extract_json(str(t_select.output.raw if t_select.output else ""))
            sel_entries = sel_raw.get("selected", []) if isinstance(sel_raw, dict) else []
            selected: list[Paper] = []
            for e in sel_entries:
                p = by_id.get(e.get("id"))
                if p is None:
                    continue
                selected.append(
                    p.model_copy(update={"relevance_score": float(e.get("relevance_score", 0.5))})
                )
            if not selected:
                # Fallback: 8 most recent.
                selected = sorted(
                    candidates,
                    key=lambda p: p.publication_date or date(1900, 1, 1),
                    reverse=True,
                )[:8]
            self.state.selected = selected[:12]
        except Exception as e:  # noqa: BLE001
            log.exception("parsing selector output failed")
            self.state.errors.append(f"selector parse: {e}")
            self.state.selected = candidates[:8]

        try:
            sum_raw = _extract_json(str(t_summarize.output.raw if t_summarize.output else ""))
            sum_entries = sum_raw.get("summaries", []) if isinstance(sum_raw, dict) else []
            sum_by_id = {e.get("id"): e.get("summary", "") for e in sum_entries}
            self.state.summarized = [
                p.model_copy(update={"summary": sum_by_id.get(_paper_id(p))})
                for p in self.state.selected
            ]
        except Exception as e:  # noqa: BLE001
            log.exception("parsing summarizer output failed")
            self.state.errors.append(f"summarizer parse: {e}")
            self.state.summarized = self.state.selected

        try:
            cmp_raw = _extract_json(str(t_compare.output.raw if t_compare.output else ""))
            self.state.comparison = (
                cmp_raw.get("comparison", "") if isinstance(cmp_raw, dict) else ""
            )
        except Exception as e:  # noqa: BLE001
            log.warning("parsing comparator output failed: %s", e)
            self.state.comparison = ""

        try:
            w_raw = _extract_json(str(t_write.output.raw if t_write.output else ""))
            if not isinstance(w_raw, dict):
                raise ValueError("writer output not a JSON object")
            self.state.report = ResearchReport(
                query=self.state.query,
                executive_summary=w_raw.get("executive_summary", ""),
                sections=[
                    ReportSection(
                        heading=s.get("heading", ""),
                        body_markdown=s.get("body_markdown", ""),
                        cited_paper_ids=s.get("cited_paper_ids", []),
                    )
                    for s in w_raw.get("sections", [])
                ],
                compared_findings=w_raw.get("compared_findings", self.state.comparison),
                open_questions=w_raw.get("open_questions", []),
                sources=self.state.summarized,
                confidence=w_raw.get("confidence"),
            )
        except Exception as e:  # noqa: BLE001
            log.exception("parsing writer output failed")
            self.state.errors.append(f"writer parse: {e}")
            self.state.report = ResearchReport(
                query=self.state.query,
                executive_summary="(writer failed; see run.json errors)",
                sections=[],
                compared_findings=self.state.comparison,
                open_questions=[],
                sources=self.state.summarized,
                confidence=0.0,
            )

        try:
            c_raw = _extract_json(str(t_critic.output.raw if t_critic.output else ""))
            self.state.critique = (
                c_raw.get("critique") if isinstance(c_raw, dict) else str(c_raw)
            )
        except Exception as e:  # noqa: BLE001
            log.warning("parsing critic output failed: %s", e)
            self.state.critique = None
