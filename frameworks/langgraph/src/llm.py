"""`build_llm(config)` — the per-framework adapter bridging shared
ProviderConfig to LangChain's native chat-model classes.

Kept intentionally narrow: one function, no mixins, no abstract base.
"""

from __future__ import annotations

import os

from langchain_core.language_models import BaseChatModel

from shared.providers import ProviderConfig


def build_llm(config: ProviderConfig) -> BaseChatModel:
    if config.provider == "ollama":
        from langchain_ollama import ChatOllama

        # Ollama's default num_ctx is 2048, which truncates our longer prompts
        # (paper_selection + writer feed tens of thousands of tokens). Override
        # explicitly so JSON responses aren't silently cut short.
        num_ctx = int(os.environ.get("OLLAMA_NUM_CTX", "16384"))

        return ChatOllama(
            model=config.model,
            base_url=config.base_url or "http://host.docker.internal:11434",
            temperature=config.temperature,
            num_predict=config.max_tokens,
            num_ctx=num_ctx,
            # format="json" pushes structured-mode on the server. Most nodes
            # already ask for JSON in the prompt — this is belt-and-braces.
            format="json",
        )

    if config.provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=config.model,
            api_key=config.require_api_key(),
            base_url=config.base_url,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
        )

    if config.provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(
            model=config.model,
            api_key=config.require_api_key(),
            temperature=config.temperature,
            max_tokens=config.max_tokens,
        )

    if config.provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=config.model,
            google_api_key=config.require_api_key(),
            temperature=config.temperature,
            max_output_tokens=config.max_tokens,
        )

    if config.provider in {"openrouter", "groq", "together"}:
        # All three expose OpenAI-compatible endpoints.
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=config.model,
            api_key=config.require_api_key(),
            base_url=config.base_url,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
        )

    raise NotImplementedError(
        f"Provider {config.provider!r} not yet adapted for the LangGraph framework. "
        f"See frameworks/langgraph/src/llm.py."
    )
