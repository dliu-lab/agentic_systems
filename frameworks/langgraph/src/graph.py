"""Assemble the 9-node LangGraph StateGraph."""

from __future__ import annotations

from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from .nodes import (
    make_comparison_node,
    make_critic_node,
    make_paper_selection_node,
    make_planner_node,
    make_source_discovery_node,
    make_source_intake_node,
    make_source_validation_node,
    make_summarizer_node,
    make_writer_node,
)
from .state import ResearchState


def build_graph(llm: BaseChatModel):
    """Return a compiled LangGraph app.

    Node order: intake → planner → discovery → validation → selection
                → summarizer → comparison → writer → critic → END
    """
    g: StateGraph = StateGraph(ResearchState)

    g.add_node("source_intake", make_source_intake_node())
    g.add_node("planner", make_planner_node(llm))
    g.add_node("source_discovery", make_source_discovery_node())
    g.add_node("source_validation", make_source_validation_node())
    g.add_node("paper_selection", make_paper_selection_node(llm))
    g.add_node("summarizer", make_summarizer_node(llm))
    g.add_node("comparison", make_comparison_node(llm))
    g.add_node("writer", make_writer_node(llm))
    g.add_node("critic", make_critic_node(llm))

    g.add_edge(START, "source_intake")
    g.add_edge("source_intake", "planner")
    g.add_edge("planner", "source_discovery")
    g.add_edge("source_discovery", "source_validation")
    g.add_edge("source_validation", "paper_selection")
    g.add_edge("paper_selection", "summarizer")
    g.add_edge("summarizer", "comparison")
    g.add_edge("comparison", "writer")
    g.add_edge("writer", "critic")
    g.add_edge("critic", END)

    # MemorySaver for v1. Upgrade to PostgresSaver once the Postgres checkpoint
    # schema is migrated (see frameworks/langgraph/notes.md §v2 TODOs).
    return g.compile(checkpointer=MemorySaver())
