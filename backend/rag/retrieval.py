"""Recuperação de trechos relevantes no vetor DB (Pinecone)."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass

from backend.config import settings
from backend.rag.embeddings import embed


@dataclass
class Snippet:
    text: str
    title: str | None
    url: str | None
    source: str | None
    score: float

    def cite(self) -> str:
        if self.title and self.url:
            return f"{self.title} ({self.url})"
        return self.url or self.title or (self.source or "wiki")


def _snippet_from_match(match) -> Snippet | None:
    md = getattr(match, "metadata", None) or {}
    text = (md.get("text") or md.get("content") or "").strip()
    if not text:
        return None
    return Snippet(
        text=text,
        title=md.get("title"),
        url=md.get("url") or md.get("source_url"),
        source=md.get("source"),
        score=float(getattr(match, "score", 0.0) or 0.0),
    )


async def retrieve(
    query: str,
    top_k: int | None = None,
    *,
    namespace: str | None = None,
    vector: list[float] | None = None,
) -> list[Snippet]:
    """Embeda a query e devolve os trechos mais próximos, já normalizados.

    `namespace=None` busca no jogo base; `"sve"`/`"rsv"` na wiki do mod.
    `vector` reaproveita um embedding já feito (buscar a mesma pergunta em vários
    namespaces não precisa embedar de novo).
    """
    from backend.db.pinecone_db import query_stardew_valley_content

    k = top_k or settings.RAG_TOP_K
    if vector is None:
        vector = await embed(query)
    response = await query_stardew_valley_content(vector, top_k=k, namespace=namespace)
    matches = getattr(response, "matches", None) or []

    snippets: list[Snippet] = []
    for m in matches:
        s = _snippet_from_match(m)
        if s:
            snippets.append(s)
    return snippets


async def retrieve_multi(
    query: str,
    namespaces: list[str | None],
    top_k: int | None = None,
    mod_query: str | None = None,
) -> list[list[Snippet]]:
    """A mesma busca em vários namespaces (jogo base + mods), embedando cada texto
    uma vez só. `mod_query` (a busca em inglês) vale pros namespaces de mod —
    as wikis dos mods são em inglês; o jogo base (None) usa `query`.
    Devolve uma lista de trechos por namespace, na ordem recebida; um namespace
    que falhar volta vazio sem derrubar os outros."""
    mod_text = mod_query or query
    texts = list(dict.fromkeys(
        [query if ns is None else mod_text for ns in namespaces]
    ))
    vectors = dict(zip(texts, await asyncio.gather(*(embed(t) for t in texts))))

    async def one(ns: str | None) -> list[Snippet]:
        text = query if ns is None else mod_text
        try:
            return await retrieve(text, top_k, namespace=ns, vector=vectors[text])
        except Exception as e:  # noqa: BLE001
            print(f"[retrieval] namespace {ns or 'padrão'} falhou: {e}")
            return []

    return list(await asyncio.gather(*(one(ns) for ns in namespaces)))
