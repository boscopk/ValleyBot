"""Cliente Pinecone (base de conhecimento vetorial).

Cliente e índice são preguiçosos — importar este módulo não exige env nem rede.
Embeddings ficam em `backend.rag.embeddings`, não aqui.
"""
from __future__ import annotations

import asyncio
from functools import lru_cache
from typing import Any, Dict, List, Optional

from backend.config import settings


@lru_cache
def _client():
    if not settings.PINECONE_API_KEY:
        raise RuntimeError("PINECONE_API_KEY não configurada no .env")
    from pinecone import Pinecone

    return Pinecone(api_key=settings.PINECONE_API_KEY)


@lru_cache
def get_index():
    return _client().Index(settings.PINECONE_INDEX_NAME)


def ensure_index_exists(dimension: int = 384):
    """Garante que o índice existe (cria serverless na região configurada)."""
    from pinecone import ServerlessSpec

    pc = _client()
    if settings.PINECONE_INDEX_NAME not in pc.list_indexes().names():
        print(f"[pinecone] criando índice '{settings.PINECONE_INDEX_NAME}' (dim={dimension})…")
        pc.create_index(
            name=settings.PINECONE_INDEX_NAME,
            dimension=dimension,
            metric="cosine",
            spec=ServerlessSpec(cloud="aws", region=settings.PINECONE_ENVIRONMENT),
        )
    return get_index()


def delete_index() -> bool:
    """Apaga o índice inteiro (estrutura + vetores), não só os vetores.

    Precisa disso (em vez de só wipe_index) quando a dimensão do embedding muda
    — um índice existente não aceita vetor de dimensão diferente da que foi
    criado; ensure_index_exists só cria se não existir, então pra migrar de
    verdade é preciso apagar o índice velho primeiro.
    """
    try:
        pc = _client()
        if settings.PINECONE_INDEX_NAME in pc.list_indexes().names():
            pc.delete_index(settings.PINECONE_INDEX_NAME)
            get_index.cache_clear()
            print(f"[pinecone] índice '{settings.PINECONE_INDEX_NAME}' apagado.")
        return True
    except Exception as e:  # noqa: BLE001
        print(f"[pinecone] delete_index: {e}")
        return False


def wipe_index(namespace: Optional[str] = None) -> bool:
    """Apaga TODOS os vetores (do namespace dado, ou de todos). Usado no rebuild limpo."""
    try:
        get_index().delete(delete_all=True, namespace=namespace)
        print(f"[pinecone] índice limpo (namespace={namespace or 'todos'}).")
        return True
    except Exception as e:  # noqa: BLE001
        print(f"[pinecone] wipe_index: {e}")
        return False


def upsert_embeddings(vectors: List[Dict[str, Any]], namespace: Optional[str] = None) -> bool:
    try:
        get_index().upsert(vectors=vectors, namespace=namespace)
        return True
    except Exception as e:  # noqa: BLE001
        print(f"[pinecone] upsert_embeddings: {e}")
        return False


def delete_embeddings(ids: List[str], namespace: Optional[str] = None) -> bool:
    try:
        get_index().delete(ids=ids, namespace=namespace)
        return True
    except Exception as e:  # noqa: BLE001
        print(f"[pinecone] delete_embeddings: {e}")
        return False


def store_stardew_valley_chunk(
    chunk_id: str, content: str, embedding: List[float], metadata: Dict[str, Any],
    namespace: Optional[str] = None,
) -> bool:
    vector = {"id": chunk_id, "values": embedding, "metadata": {"text": content, **metadata}}
    return upsert_embeddings([vector], namespace=namespace)


async def query_stardew_valley_content(
    query_embedding: List[float], top_k: int = 5, namespace: Optional[str] = None
):
    """Consulta o índice com um embedding já gerado. Devolve o objeto de resposta do Pinecone.

    O client do Pinecone é síncrono — roda em thread (asyncio.to_thread) pra não
    travar o event loop durante a chamada de rede (mesmo motivo do embed() em
    backend/rag/retrieval.py e dos clients em backend/db/supabase.py).

    `namespace=None` é o jogo base; mods moram em `sve` / `rsv`.
    """
    try:
        return await asyncio.to_thread(
            get_index().query,
            vector=query_embedding,
            top_k=top_k,
            include_metadata=True,
            namespace=namespace or "",
        )
    except Exception as e:  # noqa: BLE001
        print(f"[pinecone] query_stardew_valley_content: {e}")
        return None
