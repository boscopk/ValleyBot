"""Embedding local: sentence-transformers (PyTorch) rodando no próprio processo.

Ativado com `EMBEDDING_PROVIDER=local` (dependências em `requirements-local.txt`).
Não é o padrão em produção: modelo + PyTorch ocupam ~650MB de RAM, o que estoura
os 512MB de hospedagem grátis antes de qualquer usuário conectar. Serve pra rodar
sem chave de API de embedding, offline, ou pra comparar qualidade com o provedor
via API — o índice `valleybot-index` (384 dims) foi construído com este modelo.

O modelo é preguiçoso: só é baixado/carregado no primeiro uso, não no import.
`encode()` é síncrono e pesado em CPU, por isso roda em thread
(`asyncio.to_thread`) — chamado direto, travaria o event loop inteiro.
"""
from __future__ import annotations

import asyncio
import threading
from typing import TYPE_CHECKING

from backend.config import settings

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

_model: "SentenceTransformer | None" = None
_lock = threading.Lock()


def _get_model() -> "SentenceTransformer":
    global _model
    if _model is None:
        with _lock:
            if _model is None:
                try:
                    from sentence_transformers import SentenceTransformer
                except ImportError as e:
                    raise RuntimeError(
                        "EMBEDDING_PROVIDER=local exige sentence-transformers "
                        "(pip install -r requirements-local.txt)."
                    ) from e
                _model = SentenceTransformer(settings.EMBEDDING_MODEL)
    return _model


def _encode(texts: list[str]) -> list[list[float]]:
    vecs = _get_model().encode(list(texts), show_progress_bar=False)
    return [v.tolist() if hasattr(v, "tolist") else list(v) for v in vecs]


async def embed(text: str) -> list[float]:
    return (await asyncio.to_thread(_encode, [text]))[0]


async def embed_batch(texts: list[str]) -> list[list[float]]:
    return await asyncio.to_thread(_encode, texts)


def dimension() -> int:
    return _get_model().get_sentence_embedding_dimension()
