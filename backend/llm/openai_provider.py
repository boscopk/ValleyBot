"""Provedor OpenAI — SDK novo (>=1.0), cliente assíncrono."""
from __future__ import annotations

from backend.config import settings
from backend.llm.base import LLMError, LLMProvider

DEFAULT_MODEL = "gpt-4o-mini"


class OpenAIProvider(LLMProvider):
    name = "openai"

    def __init__(self) -> None:
        if not settings.OPENAI_API_KEY:
            raise LLMError("OPENAI_API_KEY não configurada.")
        self.model = settings.LLM_MODEL or DEFAULT_MODEL
        try:
            from openai import AsyncOpenAI
        except ImportError as e:  # pragma: no cover
            raise LLMError("Pacote 'openai' (>=1.0) não instalado.") from e
        self._client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

    async def complete(
        self,
        *,
        system: str,
        user: str,
        max_tokens: int = 800,
        temperature: float = 0.5,
        reasoning: str | None = None,  # não suportado aqui: ignorado
    ) -> str:
        resp = await self._client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            max_tokens=max_tokens,
            temperature=temperature,
        )
        return (resp.choices[0].message.content or "").strip()
