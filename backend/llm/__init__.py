"""Fábrica de provedor de LLM. Trocar de modelo = mudar `LLM_PROVIDER` no .env.

Se `LLM_FALLBACK_PROVIDER` estiver configurado (default: "groq"), o provider
principal é envolvido num fallback automático: se `complete()` falhar (ex.: o
free tier do Gemini devolvendo 503 em alta demanda), tenta de novo no provider
de fallback antes de desistir.
"""
from __future__ import annotations

import asyncio
from functools import lru_cache

from backend.config import settings
from backend import telemetry
from backend.llm.base import LLMError, LLMProvider

_PROVIDERS = {"gemini", "openai", "anthropic", "groq"}


def _build(provider: str) -> LLMProvider:
    if provider not in _PROVIDERS:
        raise LLMError(
            f"Provider de LLM inválido: {provider!r}. Use um de: {', '.join(sorted(_PROVIDERS))}."
        )
    if provider == "gemini":
        from backend.llm.gemini import GeminiProvider

        return GeminiProvider()
    if provider == "openai":
        from backend.llm.openai_provider import OpenAIProvider

        return OpenAIProvider()
    if provider == "groq":
        from backend.llm.groq_provider import GroqProvider

        return GroqProvider()
    from backend.llm.anthropic_provider import AnthropicProvider

    return AnthropicProvider()


class _TimeoutLLM(LLMProvider):
    """Corta o provedor depois de LLM_TIMEOUT_SECONDS (vira LLMError → fallback)."""

    def __init__(self, inner: LLMProvider) -> None:
        self._inner = inner
        self.name = inner.name
        self.model = inner.model

    async def complete(self, **kwargs) -> str:
        # Raciocínio "medium" (perguntas amplas) demora mais: prazo maior.
        timeout = (
            settings.LLM_REASONING_TIMEOUT_SECONDS
            if kwargs.get("reasoning") == "medium"
            else settings.LLM_TIMEOUT_SECONDS
        )
        try:
            return await asyncio.wait_for(self._inner.complete(**kwargs), timeout=timeout)
        except asyncio.TimeoutError as e:
            raise LLMError(f"{self._inner.name} não respondeu em {timeout:.0f}s") from e


class _FallbackLLM(LLMProvider):
    """Tenta `primary`; se falhar, tenta `fallback` antes de propagar o erro."""

    name = "fallback"

    def __init__(self, primary: LLMProvider, fallback: LLMProvider) -> None:
        self._primary = primary
        self._fallback = fallback
        self.name = f"{primary.name}+{fallback.name}"
        self.model = primary.model

    @property
    def primary(self) -> LLMProvider:
        """Só o provedor principal — pra chamadas auxiliares que podem falhar
        sem problema (não gastam a cota do fallback, ex.: Gemini 20/dia)."""
        return self._primary

    async def complete(self, **kwargs) -> str:
        try:
            answer = await self._primary.complete(**kwargs)
            telemetry.set_llm_used(self._primary.name, False)
            return answer
        except Exception as e:  # noqa: BLE001 — qualquer falha do primário tenta o fallback
            print(f"[llm] {self._primary.name} falhou ({e}); tentando fallback {self._fallback.name}.")
            answer = await self._fallback.complete(**kwargs)
            telemetry.set_llm_used(self._fallback.name, True)
            return answer


@lru_cache
def get_llm() -> LLMProvider:
    primary = _TimeoutLLM(_build(settings.LLM_PROVIDER))

    fallback_name = settings.LLM_FALLBACK_PROVIDER
    if not fallback_name or fallback_name == settings.LLM_PROVIDER:
        return primary

    try:
        fallback = _TimeoutLLM(_build(fallback_name))
    except LLMError as e:
        print(f"[llm] fallback {fallback_name!r} indisponível ({e}); seguindo só com {primary.name}.")
        return primary

    return _FallbackLLM(primary, fallback)


__all__ = ["get_llm", "LLMProvider", "LLMError"]
