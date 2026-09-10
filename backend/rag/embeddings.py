"""Embeddings locais via sentence-transformers.

Um único lugar carrega o modelo (antes era carregado em 3 arquivos diferentes).
O modelo é preguiçoso: só é baixado/carregado no primeiro uso, não no import —
assim `import backend...` continua leve para testes e para o CLI.
"""
from __future__ import annotations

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
                from sentence_transformers import SentenceTransformer

                _model = SentenceTransformer(settings.EMBEDDING_MODEL)
    return _model


def embed(text: str) -> list[float]:
    """Gera o embedding de um texto."""
    vec = _get_model().encode(text, show_progress_bar=False)
    return vec.tolist() if hasattr(vec, "tolist") else list(vec)


def embed_batch(texts: list[str]) -> list[list[float]]:
    """Gera embeddings de vários textos de uma vez (usado na ingestão)."""
    vecs = _get_model().encode(list(texts), show_progress_bar=False)
    return [v.tolist() if hasattr(v, "tolist") else list(v) for v in vecs]
