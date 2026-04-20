"""CrewAI `Agent` factories — one per stage of the research workflow.

CrewAI's agent abstraction is persona-oriented: every Agent is defined by
a ``role``, ``goal``, and ``backstory``. The shared prompt text lives in
``shared.prompts`` and is funneled here as backstory so the LLM sees the
same instructions across frameworks.
"""

from __future__ import annotations

from crewai import Agent, LLM

from shared.prompts import (
    COMPARISON_PROMPT,
    CRITIC_PROMPT,
    PLANNER_PROMPT,
    SOURCE_SELECTION_PROMPT,
    SUMMARIZER_PROMPT,
    WRITER_PROMPT,
)


def _agent(role: str, goal: str, backstory: str, llm: LLM) -> Agent:
    return Agent(
        role=role,
        goal=goal,
        backstory=backstory,
        llm=llm,
        allow_delegation=False,
        verbose=False,
        max_iter=3,
    )


def make_planner(llm: LLM) -> Agent:
    return _agent(
        role="Research Planner",
        goal="Decompose the research query into well-scoped subtopics with search keywords.",
        backstory=PLANNER_PROMPT,
        llm=llm,
    )


def make_paper_selector(llm: LLM) -> Agent:
    return _agent(
        role="Paper Selector",
        goal="Choose the 6-12 most relevant papers from the validated candidate pool.",
        backstory=SOURCE_SELECTION_PROMPT,
        llm=llm,
    )


def make_summarizer(llm: LLM) -> Agent:
    return _agent(
        role="Paper Summarizer",
        goal="Produce a concise, faithful summary of each selected paper tied to the research query.",
        backstory=SUMMARIZER_PROMPT,
        llm=llm,
    )


def make_comparator(llm: LLM) -> Agent:
    return _agent(
        role="Comparative Analyst",
        goal="Synthesize cross-paper findings — agreements, disagreements, and gaps.",
        backstory=COMPARISON_PROMPT,
        llm=llm,
    )


def make_writer(llm: LLM) -> Agent:
    return _agent(
        role="Report Writer",
        goal="Compose the final structured research report with executive summary and sections.",
        backstory=WRITER_PROMPT,
        llm=llm,
    )


def make_critic(llm: LLM) -> Agent:
    return _agent(
        role="Report Critic",
        goal="Flag factual, structural, or sourcing issues in the draft report.",
        backstory=CRITIC_PROMPT,
        llm=llm,
    )
