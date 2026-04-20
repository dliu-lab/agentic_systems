"""Canonical agent prompts reused across frameworks.

Every framework loads the same prompt strings from this module so the LLM
sees identical instructions — the comparison is then about *how* each
framework composes and routes these prompts, not about prompt quality.
"""

from .agents import (
    COMPARISON_PROMPT,
    CRITIC_PROMPT,
    PLANNER_PROMPT,
    SOURCE_DISCOVERY_PROMPT,
    SOURCE_INTAKE_PROMPT,
    SOURCE_SELECTION_PROMPT,
    SOURCE_VALIDATION_PROMPT,
    SUMMARIZER_PROMPT,
    WRITER_PROMPT,
)

__all__ = [
    "COMPARISON_PROMPT",
    "CRITIC_PROMPT",
    "PLANNER_PROMPT",
    "SOURCE_DISCOVERY_PROMPT",
    "SOURCE_INTAKE_PROMPT",
    "SOURCE_SELECTION_PROMPT",
    "SOURCE_VALIDATION_PROMPT",
    "SUMMARIZER_PROMPT",
    "WRITER_PROMPT",
]
