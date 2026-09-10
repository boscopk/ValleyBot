"""Fábrica de provedor de LLM. Trocar de modelo = mudar `LLM_PROVIDER` no .env."""
from __future__ import annotations

from functools import lru_cache

from backend.config import settings
from backend.llm.base import LLMError, LLMProvider

_PROVIDERS = {"gemini", "openai", "anthropic"}


@lru_cache
def get_llm() -> LLMProvider:
    provider = settings.LLM_PROVIDER
    if provider not in _PROVIDERS:
        raise LLMError(
            f"LLM_PROVIDER inválido: {provider!r}. Use um de: {', '.join(sorted(_PROVIDERS))}."
        )

    if provider == "gemini":
        from backend.llm.gemini import GeminiProvider

        return GeminiProvider()
    if provider == "openai":
        from backend.llm.openai_provider import OpenAIProvider

        return OpenAIProvider()
    from backend.llm.anthropic_provider import AnthropicProvider

    return AnthropicProvider()


__all__ = ["get_llm", "LLMProvider", "LLMError"]
