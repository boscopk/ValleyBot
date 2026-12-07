"""Provedor Anthropic (Claude) — SDK oficial `anthropic`, cliente assíncrono."""
from __future__ import annotations

from backend.config import settings
from backend.llm.base import LLMError, LLMProvider

DEFAULT_MODEL = "claude-haiku-4-5"  # modelo barato atual da Anthropic


class AnthropicProvider(LLMProvider):
    name = "anthropic"

    def __init__(self) -> None:
        if not settings.ANTHROPIC_API_KEY:
            raise LLMError("ANTHROPIC_API_KEY não configurada.")
        self.model = settings.LLM_MODEL or DEFAULT_MODEL
        try:
            from anthropic import AsyncAnthropic
        except ImportError as e:  # pragma: no cover
            raise LLMError("Pacote 'anthropic' não instalado.") from e
        self._client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)

    async def complete(
        self,
        *,
        system: str,
        user: str,
        max_tokens: int = 800,
        temperature: float = 0.5,
        reasoning: str | None = None,  # não suportado aqui: ignorado
    ) -> str:
        resp = await self._client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return "".join(
            block.text for block in resp.content if getattr(block, "type", None) == "text"
        ).strip()
