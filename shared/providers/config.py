"""Shared provider configuration.

Every framework reads a `ProviderConfig` from the environment and passes it to
its own `build_llm(config)` adapter, which returns the framework's native LLM
object. The abstraction stops at config — not at the LLM class itself — so
native framework features (streaming, tool schemas, structured output) stay
observable in the comparison.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Literal

ProviderName = Literal[
    "ollama",
    "openai",
    "anthropic",
    "google",
    "azure",
    "bedrock",
    "openrouter",
    "groq",
    "together",
]

_SUPPORTED: set[str] = set(ProviderName.__args__)  # type: ignore[attr-defined]


@dataclass(frozen=True)
class ProviderConfig:
    """Provider-neutral configuration read from env.

    Frameworks must not subclass this. If a provider needs extra fields,
    stash them in ``extra`` and document the contract in
    ``docs/model-provider-notes.md``.
    """

    provider: ProviderName
    model: str
    base_url: str | None = None
    api_key: str | None = None
    temperature: float = 0.2
    max_tokens: int = 4096
    extra: dict[str, str] = field(default_factory=dict)

    def require_api_key(self) -> str:
        if not self.api_key:
            raise RuntimeError(
                f"provider={self.provider!r} requires an API key but none was set "
                f"in the environment."
            )
        return self.api_key


def _env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name, default)
    return value if value not in (None, "") else default


def load_provider_config() -> ProviderConfig:
    """Read a ProviderConfig from standard env vars.

    See .env.example for the full set of variables.
    """
    provider = (_env("MODEL_PROVIDER", "ollama") or "ollama").lower()
    if provider not in _SUPPORTED:
        raise ValueError(
            f"MODEL_PROVIDER={provider!r} is not supported. "
            f"Supported: {sorted(_SUPPORTED)}"
        )

    temperature = float(_env("MODEL_TEMPERATURE", "0.2") or 0.2)
    max_tokens = int(_env("MODEL_MAX_TOKENS", "4096") or 4096)

    if provider == "ollama":
        return ProviderConfig(
            provider="ollama",
            model=_env("OLLAMA_MODEL", "gemma4:31b-it-bf16") or "gemma4:31b-it-bf16",
            base_url=_env("OLLAMA_BASE_URL", "http://host.docker.internal:11434"),
            api_key=None,
            temperature=temperature,
            max_tokens=max_tokens,
        )
    if provider == "openai":
        return ProviderConfig(
            provider="openai",
            model=_env("OPENAI_MODEL", "gpt-4o-mini") or "gpt-4o-mini",
            base_url=_env("OPENAI_BASE_URL"),
            api_key=_env("OPENAI_API_KEY"),
            temperature=temperature,
            max_tokens=max_tokens,
        )
    if provider == "anthropic":
        return ProviderConfig(
            provider="anthropic",
            model=_env("ANTHROPIC_MODEL", "claude-sonnet-4-6") or "claude-sonnet-4-6",
            api_key=_env("ANTHROPIC_API_KEY"),
            temperature=temperature,
            max_tokens=max_tokens,
        )
    if provider == "google":
        return ProviderConfig(
            provider="google",
            model=_env("GOOGLE_MODEL", "gemini-2.0-flash") or "gemini-2.0-flash",
            api_key=_env("GOOGLE_API_KEY"),
            temperature=temperature,
            max_tokens=max_tokens,
        )
    if provider == "azure":
        return ProviderConfig(
            provider="azure",
            model=_env("AZURE_OPENAI_DEPLOYMENT", "") or "",
            base_url=_env("AZURE_OPENAI_ENDPOINT"),
            api_key=_env("AZURE_OPENAI_API_KEY"),
            temperature=temperature,
            max_tokens=max_tokens,
            extra={"api_version": _env("AZURE_OPENAI_API_VERSION", "2024-10-21") or ""},
        )
    if provider == "bedrock":
        return ProviderConfig(
            provider="bedrock",
            model=_env("BEDROCK_MODEL", "anthropic.claude-3-5-sonnet-20240620-v1:0")
            or "anthropic.claude-3-5-sonnet-20240620-v1:0",
            api_key=None,  # Bedrock uses AWS SigV4, not a bearer key
            temperature=temperature,
            max_tokens=max_tokens,
            extra={"region": _env("AWS_REGION", "us-east-1") or "us-east-1"},
        )
    if provider == "openrouter":
        return ProviderConfig(
            provider="openrouter",
            model=_env("OPENROUTER_MODEL", "meta-llama/llama-3.1-70b-instruct")
            or "meta-llama/llama-3.1-70b-instruct",
            base_url=_env("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
            api_key=_env("OPENROUTER_API_KEY"),
            temperature=temperature,
            max_tokens=max_tokens,
        )
    if provider == "groq":
        return ProviderConfig(
            provider="groq",
            model=_env("GROQ_MODEL", "llama-3.1-70b-versatile") or "llama-3.1-70b-versatile",
            base_url=_env("GROQ_BASE_URL", "https://api.groq.com/openai/v1"),
            api_key=_env("GROQ_API_KEY"),
            temperature=temperature,
            max_tokens=max_tokens,
        )
    if provider == "together":
        return ProviderConfig(
            provider="together",
            model=_env("TOGETHER_MODEL", "meta-llama/Meta-Llama-3.1-70B-Instruct-Turbo")
            or "meta-llama/Meta-Llama-3.1-70B-Instruct-Turbo",
            base_url=_env("TOGETHER_BASE_URL", "https://api.together.xyz/v1"),
            api_key=_env("TOGETHER_API_KEY"),
            temperature=temperature,
            max_tokens=max_tokens,
        )
    raise AssertionError(f"unreachable: provider={provider}")
