"""Provedor Gemini (Google) — SDK `google-genai`. Tem free tier real (modelos Flash)."""
from __future__ import annotations

from backend.config import settings
from backend.llm.base import LLMError, LLMProvider

DEFAULT_MODEL = "gemini-2.0-flash"  # override via LLM_MODEL; use um modelo Flash p/ free tier


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self) -> None:
        if not settings.GEMINI_API_KEY:
            raise LLMError("GEMINI_API_KEY não configurada.")
        self.model = settings.LLM_MODEL or DEFAULT_MODEL
        try:
            from google import genai
        except ImportError as e:  # pragma: no cover
            raise LLMError("Pacote 'google-genai' não instalado (pip install google-genai).") from e
        self._client = genai.Client(api_key=settings.GEMINI_API_KEY)

    async def complete(
        self, *, system: str, user: str, max_tokens: int = 800, temperature: float = 0.5
    ) -> str:
        resp = await self._client.aio.models.generate_content(
            model=self.model,
            contents=user,
            config={
                "system_instruction": system,
                "max_output_tokens": max_tokens,
                "temperature": temperature,
            },
        )
        return (getattr(resp, "text", None) or "").strip()
