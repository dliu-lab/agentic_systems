"""Smoke tests — fast checks that don't hit LLMs, networks, or Docker.

The goal is to catch shape regressions (graph compiles, state contract
holds, output renders) in < 2s on CI. Anything that requires Ollama or
the real search APIs belongs in an integration test, not here.
"""

from __future__ import annotations

from datetime import datetime
from uuid import uuid4

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from shared.output import render_markdown
from shared.schemas import Paper, ReportSection, ResearchReport, RunMetadata

from src.graph import build_graph
from src.state import ResearchState


def test_graph_compiles_with_fake_llm():
    """Graph assembly should not depend on any live LLM — compilation is
    pure topology. A failure here means we broke node wiring."""
    llm = FakeListChatModel(responses=["{}"])
    graph = build_graph(llm)

    # Use the public get_graph() view rather than the compiled-object internals
    # so this survives minor LangGraph version bumps.
    node_names = set(graph.get_graph().nodes.keys())
    expected = {
        "source_intake",
        "planner",
        "source_discovery",
        "source_validation",
        "paper_selection",
        "summarizer",
        "comparison",
        "writer",
        "critic",
    }
    assert expected.issubset(node_names), f"missing nodes: {expected - node_names}"


def test_research_state_accepts_minimal_init():
    """A fresh run starts with only a handful of fields populated; the
    TypedDict must accept that partial shape without complaint."""
    state: ResearchState = {
        "run_id": uuid4(),
        "started_at": datetime.utcnow(),
        "query": "test query",
        "ad_hoc_urls": [],
        "errors": [],
    }
    assert state["query"] == "test query"
    assert state["errors"] == []


def test_render_markdown_with_minimal_report():
    """Writer should produce a renderable report even when every optional
    field is empty. This guards against the 'what if the LLM returns
    nothing useful' path."""
    report = ResearchReport(
        query="q",
        executive_summary="summary",
        sections=[
            ReportSection(
                heading="Background",
                body_markdown="body text",
                cited_paper_ids=["arxiv:2401.00001"],
            )
        ],
        compared_findings="compared",
        open_questions=["Why?"],
        sources=[
            Paper(
                title="t",
                authors=["a", "b"],
                source_platform="arxiv",
                url="https://example.com",
                arxiv_id="2401.00001",
            )
        ],
        confidence=0.75,
    )
    md = render_markdown(report, critique=None)
    assert "# Research Report" in md
    assert "## Executive Summary" in md
    assert "## Sources" in md
    assert "arxiv:2401.00001" in md
    assert "confidence: 0.75" in md


def test_render_markdown_includes_critique_when_present():
    report = ResearchReport(
        query="q",
        executive_summary="s",
        sections=[],
        compared_findings="c",
        open_questions=[],
        sources=[],
    )
    md = render_markdown(report, critique="needs more sources on X")
    assert "## Critique" in md
    assert "needs more sources on X" in md


def test_run_metadata_roundtrip():
    """RunMetadata is written to run.json — verify the model serializes
    cleanly (catches field-type regressions in the shared schema)."""
    meta = RunMetadata(
        run_id=uuid4(),
        framework="langgraph",
        query="q",
        started_at=datetime.utcnow(),
        finished_at=None,
        provider="ollama",
        model="gemma4:31b-it-bf16",
        source_count=0,
        report_path="/tmp/x.md",
    )
    payload = meta.model_dump_json()
    assert "langgraph" in payload
    assert "gemma4:31b-it-bf16" in payload


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
