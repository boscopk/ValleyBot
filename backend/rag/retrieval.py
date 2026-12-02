"""Recuperação de trechos relevantes no vetor DB (Pinecone)."""
from __future__ import annotations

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


async def retrieve(query: str, top_k: int | None = None) -> list[Snippet]:
    """Embeda a query e devolve os trechos mais próximos, já normalizados."""
    from backend.db.pinecone_db import query_stardew_valley_content

    k = top_k or settings.RAG_TOP_K
    vector = await embed(query)
    response = await query_stardew_valley_content(vector, top_k=k)
    matches = getattr(response, "matches", None) or []

    snippets: list[Snippet] = []
    for m in matches:
        s = _snippet_from_match(m)
        if s:
            snippets.append(s)
    return snippets
