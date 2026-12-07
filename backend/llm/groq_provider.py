"""Provedor Groq — API compatível com o formato OpenAI, free tier generoso.

Usado como fallback do Gemini (free tier do Gemini tem picos de 503 em alta
demanda); também pode ser o provider principal se `LLM_PROVIDER=groq`.
"""
from __future__ import annotations

import asyncio

from backend.config import settings
from backend.llm.base import LLMError, LLMProvider

# Catálogo do Groq muda com frequência (modelos são descontinuados sem muito
# aviso — ex.: llama-3.3-70b-versatile saiu de circulação). Se o fallback
# passar a dar 404 "model_not_found", confira os modelos ativos da sua conta:
# curl https://api.groq.com/openai/v1/models -H "Authorization: Bearer $GROQ_API_KEY"
# ou veja https://console.groq.com/docs/models.
DEFAULT_MODEL = "openai/gpt-oss-120b"

# reasoning_effort="low" reduz o raciocínio oculto, mas não zera (modelos
# gpt-oss não têm um "thinking_budget=0" como o Gemini) — e esses tokens de
# raciocínio consomem o mesmo orçamento de max_tokens mesmo escondidos do
# conteúdo retornado (reasoning_format="hidden"). Dá uma folga extra pra não
# cortar a resposta visível; o tamanho real continua limitado pelas instruções
# do prompt (Regras de estilo no pipeline), não por esse valor.
_REASONING_TOKEN_HEADROOM = {"low": 300, "medium": 2500}
# Estouro do limite por minuto (8000 tokens no plano grátis) numa resposta com
# raciocínio "medium": espera o que a Groq pedir (se for pouco) e tenta de novo
# com "low", que gasta bem menos — antes de cair no fallback (Gemini, cota
# diária pequena).
_RATE_LIMIT_MAX_WAIT_SECONDS = 8.0


class GroqProvider(LLMProvider):
    name = "groq"

    def __init__(self) -> None:
        if not settings.GROQ_API_KEY:
            raise LLMError("GROQ_API_KEY não configurada.")
        # Usa GROQ_MODEL (não LLM_MODEL) para não colidir com o modelo do
        # provider principal quando o Groq entra só como fallback.
        self.model = settings.GROQ_MODEL or DEFAULT_MODEL
        try:
            from groq import AsyncGroq
        except ImportError as e:  # pragma: no cover
            raise LLMError("Pacote 'groq' não instalado (pip install groq).") from e
        self._client = AsyncGroq(api_key=settings.GROQ_API_KEY)
        # Modelos openai/gpt-oss-* são "de raciocínio": por padrão (reasoning_effort
        # "medium") gastam parte do max_tokens pensando antes de responder, cortando
        # a resposta visível — mesmo problema do thinking_budget do Gemini (ver
        # gemini.py). Reduz ao mínimo e esconde o raciocínio do conteúdo retornado.
        self._is_reasoning_model = self.model.startswith("openai/gpt-oss")

    async def complete(
        self,
        *,
        system: str,
        user: str,
        max_tokens: int = 800,
        temperature: float = 0.5,
        reasoning: str | None = None,
    ) -> str:
        effort = reasoning if reasoning in _REASONING_TOKEN_HEADROOM else "low"
        try:
            return await self._create(system, user, max_tokens, temperature, effort)
        except Exception as e:  # noqa: BLE001
            wait = _rate_limit_wait(e)
            if effort == "low" or wait is None or wait > _RATE_LIMIT_MAX_WAIT_SECONDS:
                raise
            print(f"[groq] limite de tokens com raciocínio {effort}; tentando de novo com low em {wait:.1f}s")
            await asyncio.sleep(wait)
            return await self._create(system, user, max_tokens, temperature, "low")

    async def _create(
        self, system: str, user: str, max_tokens: int, temperature: float, effort: str
    ) -> str:
        extra: dict = {}
        if self._is_reasoning_model:
            extra["reasoning_effort"] = effort
            extra["reasoning_format"] = "hidden"
            max_tokens += _REASONING_TOKEN_HEADROOM[effort]

        resp = await self._client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            max_tokens=max_tokens,
            temperature=temperature,
            **extra,
        )
        return (resp.choices[0].message.content or "").strip()


def _rate_limit_wait(err: Exception) -> float | None:
    """Segundos pedidos pela Groq num 429 (header retry-after); None se não for 429."""
    if getattr(err, "status_code", None) != 429:
        return None
    headers = getattr(getattr(err, "response", None), "headers", None) or {}
    try:
        return max(0.0, float(headers.get("retry-after", "2")))
    except (TypeError, ValueError):
        return 2.0
