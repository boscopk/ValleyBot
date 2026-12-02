"""Embeddings, com três provedores escolhidos por `EMBEDDING_PROVIDER`:

- `pinecone` (padrão, produção): modelo hospedado pelo próprio Pinecone
  (`llama-text-embed-v2`). Processo leve, e o plano grátis do Pinecone inclui
  5M tokens/mês de embedding — sem cartão, mesma chave do vetor DB.
- `gemini`: API do Gemini (`gemini-embedding-001`). Processo leve, mas o free
  tier limita a 1.000 textos/dia (a migração da base inteira não cabe num dia).
- `local`: sentence-transformers/PyTorch no próprio processo
  (`backend/rag/local_embeddings.py`). ~700MB de RAM; sem custo por chamada.

Vetores de provedores/modelos diferentes não são comparáveis: cada provedor
precisa do seu próprio índice no Pinecone (`PINECONE_INDEX_NAME`).
"""
from __future__ import annotations

import asyncio
from functools import lru_cache
from typing import TYPE_CHECKING

from backend.config import settings
from backend.llm.base import LLMError

if TYPE_CHECKING:
    from google.genai import Client


async def embed(text: str) -> list[float]:
    """Embedding de uma query de busca."""
    provider = settings.EMBEDDING_PROVIDER
    if provider == "local":
        from backend.rag import local_embeddings

        return await local_embeddings.embed(text)
    if provider == "gemini":
        return await _gemini_embed(text)
    return (await _pinecone_embed([text], input_type="query"))[0]


async def embed_batch(texts: list[str]) -> list[list[float]]:
    """Embedding de vários textos pra indexar (usado na ingestão)."""
    provider = settings.EMBEDDING_PROVIDER
    if provider == "local":
        from backend.rag import local_embeddings

        return await local_embeddings.embed_batch(texts)
    if provider == "gemini":
        return await _gemini_embed_batch(texts)
    return await _pinecone_embed(texts, input_type="passage")


def dimension() -> int:
    """Dimensão dos vetores do provedor atual (pra criar o índice no Pinecone)."""
    if settings.EMBEDDING_PROVIDER == "local":
        from backend.rag import local_embeddings

        return local_embeddings.dimension()
    return settings.EMBEDDING_DIMENSIONS


_RETRIES = 5


def _is_rate_limit(e: Exception) -> bool:
    msg = str(e)
    return "429" in msg or "RESOURCE_EXHAUSTED" in msg or "Too Many Requests" in msg


# --------------------------------------------------------------------------- #
# Pinecone (modelo hospedado)
# --------------------------------------------------------------------------- #
_PINECONE_BATCH_LIMIT = 96  # máximo de textos por chamada no embed do Pinecone


async def _pinecone_embed(texts: list[str], *, input_type: str) -> list[list[float]]:
    """`input_type` query/passage: o modelo gera vetores diferentes pra pergunta
    e pro trecho indexado (melhora a busca). O client é síncrono — roda em
    thread pra não travar o event loop."""
    from backend.db.pinecone_db import _client as pinecone_client

    params = {
        "input_type": input_type,
        "truncate": "END",
        "dimension": settings.EMBEDDING_DIMENSIONS,
    }
    out: list[list[float]] = []
    for i in range(0, len(texts), _PINECONE_BATCH_LIMIT):
        part = texts[i : i + _PINECONE_BATCH_LIMIT]
        for attempt in range(_RETRIES):
            try:
                resp = await asyncio.to_thread(
                    pinecone_client().inference.embed,
                    model=settings.EMBEDDING_MODEL,
                    inputs=part,
                    parameters=params,
                )
                break
            except Exception as e:  # noqa: BLE001
                if not _is_rate_limit(e) or attempt == _RETRIES - 1:
                    raise
                wait = 10 * (attempt + 1)
                print(f"  [embedding] rate limit, esperando {wait}s…", flush=True)
                await asyncio.sleep(wait)
        out.extend(list(e.values) for e in resp)
    return out


# --------------------------------------------------------------------------- #
# Gemini
# --------------------------------------------------------------------------- #
@lru_cache
def _client() -> "Client":
    if not settings.GEMINI_API_KEY:
        raise LLMError("GEMINI_API_KEY não configurada (necessária pro embedding).")
    from google import genai

    return genai.Client(api_key=settings.GEMINI_API_KEY)


async def _gemini_embed(text: str) -> list[float]:
    from google.genai import types

    resp = await _client().aio.models.embed_content(
        model=settings.EMBEDDING_MODEL,
        contents=text,
        config=types.EmbedContentConfig(
            task_type="RETRIEVAL_QUERY",
            output_dimensionality=settings.EMBEDDING_DIMENSIONS,
        ),
    )
    return list(resp.embeddings[0].values)


_BATCH_LIMIT = 100  # máximo de textos por chamada na API de embedding do Gemini


async def _gemini_embed_batch(texts: list[str]) -> list[list[float]]:
    """Fatia em lotes de até 100 e espera/tenta de novo em 429 — o rebuild
    inteiro da base estoura o limite por minuto do free tier, e perder um lote
    no meio deixaria buracos no índice."""
    from google.genai import types

    config = types.EmbedContentConfig(
        task_type="RETRIEVAL_DOCUMENT",
        output_dimensionality=settings.EMBEDDING_DIMENSIONS,
    )
    out: list[list[float]] = []
    for i in range(0, len(texts), _BATCH_LIMIT):
        part = texts[i : i + _BATCH_LIMIT]
        for attempt in range(_RETRIES):
            try:
                resp = await _client().aio.models.embed_content(
                    model=settings.EMBEDDING_MODEL, contents=part, config=config
                )
                break
            except Exception as e:  # noqa: BLE001
                # Limite diário não libera em minutos — esperar só atrasaria o erro.
                if not _is_rate_limit(e) or "PerDay" in str(e) or attempt == _RETRIES - 1:
                    raise
                wait = 15 * (attempt + 1)
                print(f"  [embedding] rate limit, esperando {wait}s…")
                await asyncio.sleep(wait)
        out.extend(list(e.values) for e in resp.embeddings)
    return out
