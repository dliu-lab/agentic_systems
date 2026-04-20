"""Smoke tests — fast, no LLM calls, no network, no Docker.

Goal: catch shape regressions (state contract, agent factories, JSON
extractor) in < 2s. Real crew execution lives in integration tests.
"""

from __future__ import annotations

from datetime import datetime
from uuid import uuid4

import pytest

from shared.schemas import RunMetadata

from src.flow import _dedup, _extract_json, _paper_id
from src.state import ResearchState, Subtopic


def test_research_state_defaults_are_constructible():
    """Flow[ResearchState] requires default-constructibility — if a field
    is added without a default, the framework will fail at kickoff."""
    state = ResearchState()
    assert state.query == ""
    assert state.errors == []
    assert state.ad_hoc_papers == []
    assert state.report is None


def test_research_state_mutation_round_trip():
    state = ResearchState(query="test", ad_hoc_urls=["https://arxiv.org/abs/2401.0"])
    state.subtopics.append(Subtopic(subtopic="A", search_keywords=["x", "y"]))
    assert state.subtopics[0].subtopic == "A"
    assert "x" in state.subtopics[0].search_keywords


def test_extract_json_strips_code_fences():
    wrapped = '```json\n{"a": 1}\n```'
    assert _extract_json(wrapped) == {"a": 1}


def test_extract_json_finds_nested_object():
    noisy = 'Here is your answer: {"selected": [{"id": "x"}]} hope this helps!'
    assert _extract_json(noisy) == {"selected": [{"id": "x"}]}


def test_extract_json_raises_on_unparsable():
    with pytest.raises(ValueError):
        _extract_json("no json here at all")


def test_paper_id_fallback_chain():
    from shared.schemas import Paper

    p = Paper(
        title="Deep Agents: A Survey",
        source_platform="arxiv",
        url="https://arxiv.org/abs/2401.00001",
        arxiv_id="2401.00001",
    )
    assert _paper_id(p) == "2401.00001"


def test_dedup_prefers_first_occurrence():
    from shared.schemas import Paper

    papers = [
        Paper(title="X", source_platform="arxiv", url="https://a", arxiv_id="ID1"),
        Paper(title="X dup", source_platform="crossref", url="https://b", arxiv_id="ID1"),
        Paper(title="Y", source_platform="arxiv", url="https://c", arxiv_id="ID2"),
    ]
    out = _dedup(papers)
    assert len(out) == 2
    assert out[0].source_platform == "arxiv"
    assert out[1].arxiv_id == "ID2"


def test_run_metadata_roundtrip():
    meta = RunMetadata(
        run_id=uuid4(),
        framework="crewai",
        query="q",
        started_at=datetime.utcnow(),
        finished_at=None,
        provider="ollama",
        model="gemma4:31b-it-bf16",
        source_count=0,
        report_path="/tmp/x.md",
    )
    payload = meta.model_dump_json()
    assert "crewai" in payload
    assert "gemma4:31b-it-bf16" in payload


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
