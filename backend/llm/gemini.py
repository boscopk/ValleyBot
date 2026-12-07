"""Provedor Gemini (Google) — SDK `google-genai`. Tem free tier real (modelos Flash)."""
from __future__ import annotations

import asyncio

from backend.config import settings
from backend.llm.base import LLMError, LLMProvider

# Só picos transitórios. 429/RESOURCE_EXHAUSTED (quota do free tier) não entra:
# o servidor manda esperar 30-40s, tempo demais para segurar um request web.
_RETRY_STATUS = ("503", "UNAVAILABLE", "500", "INTERNAL")

# Alias que o Google mantém apontando para o Flash estável mais recente — evita
# quebrar quando uma versão específica é aposentada. Fixe uma versão via LLM_MODEL
# (ex.: gemini-2.5-flash) se precisar de saída determinística.
DEFAULT_MODEL = "gemini-flash-latest"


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
        self,
        *,
        system: str,
        user: str,
        max_tokens: int = 800,
        temperature: float = 0.5,
        reasoning: str | None = None,  # não suportado aqui: ignorado
    ) -> str:
        # Modelos Flash 2.5+ "pensam" antes de responder e consomem o orçamento de
        # saída nisso — sem desligar, a resposta visível vem truncada. Este chatbot
        # não precisa de raciocínio em cadeia (é QA sobre RAG), então zeramos.
        config = {
            "system_instruction": system,
            "max_output_tokens": max_tokens,
            "temperature": temperature,
            "thinking_config": {"thinking_budget": 0},
        }

        # O free tier do Gemini solta 503 esporádicos ("high demand"); tenta de novo.
        last_err: Exception | None = None
        for attempt in range(3):
            try:
                resp = await self._client.aio.models.generate_content(
                    model=self.model, contents=user, config=config
                )
                return (getattr(resp, "text", None) or "").strip()
            except Exception as e:  # noqa: BLE001
                last_err = e
                if not any(s in str(e) for s in _RETRY_STATUS) or attempt == 2:
                    break
                await asyncio.sleep(1.5 * (attempt + 1))
        raise LLMError(f"Gemini falhou: {last_err}") from last_err
