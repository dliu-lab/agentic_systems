"""`build_llm(config)` — translate shared ProviderConfig → CrewAI LLM.

CrewAI routes every call through LiteLLM, so provider selection is just a
matter of picking the right model string. The mapping follows LiteLLM's
convention: ``<provider>/<model>``.
"""

from __future__ import annotations

import os

from crewai import LLM

from shared.providers import ProviderConfig


def build_llm(config: ProviderConfig) -> LLM:
    if config.provider == "ollama":
        # CrewAI/LiteLLM can reach host Ollama via api_base. Model prefix must
        # be `ollama/` for LiteLLM to pick the right provider adapter.
        num_ctx = int(os.environ.get("OLLAMA_NUM_CTX", "16384"))
        return LLM(
            model=f"ollama/{config.model}",
            base_url=config.base_url or "http://host.docker.internal:11434",
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            # Extra LiteLLM kwargs for Ollama — num_ctx is mandatory for long
            # prompts; default of 2048 truncates selection/writer inputs.
            num_ctx=num_ctx,
        )

    if config.provider == "openai":
        return LLM(
            model=config.model,
            api_key=config.require_api_key(),
            base_url=config.base_url,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
        )

    if config.provider == "anthropic":
        return LLM(
            model=f"anthropic/{config.model}",
            api_key=config.require_api_key(),
            temperature=config.temperature,
            max_tokens=config.max_tokens,
        )

    if config.provider == "google":
        return LLM(
            model=f"gemini/{config.model}",
            api_key=config.require_api_key(),
            temperature=config.temperature,
            max_tokens=config.max_tokens,
        )

    if config.provider in {"openrouter", "groq", "together"}:
        # All three are OpenAI-compatible; LiteLLM has native prefixes too.
        prefix = {
            "openrouter": "openrouter/",
            "groq": "groq/",
            "together": "together_ai/",
        }[config.provider]
        return LLM(
            model=f"{prefix}{config.model}",
            api_key=config.require_api_key(),
            base_url=config.base_url,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
        )

    raise NotImplementedError(
        f"Provider {config.provider!r} not yet adapted for CrewAI. "
        f"See frameworks/crewai/src/llm.py."
    )
