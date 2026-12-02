from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from backend.rag.retrieval import retrieve


def _match(text="Abigail gosta de ametista", score=0.9):
    return SimpleNamespace(metadata={"text": text, "title": "Abigail", "url": "https://wiki"}, score=score)


@pytest.mark.asyncio
async def test_retrieve_offloads_embed_to_a_thread(monkeypatch):
    """embed() é síncrono/pesado — tem que rodar fora do event loop (asyncio.to_thread),
    senão trava o backend inteiro enquanto calcula (ver backend/rag/retrieval.py)."""
    calls = {"thread": False}

    def fake_embed(query):
        return [0.1, 0.2, 0.3]

    async def fake_to_thread(fn, *args):
        calls["thread"] = True
        return fn(*args)

    monkeypatch.setattr("backend.rag.retrieval.embed", fake_embed)
    monkeypatch.setattr("backend.rag.retrieval.asyncio.to_thread", fake_to_thread)
    monkeypatch.setattr(
        "backend.db.pinecone_db.query_stardew_valley_content",
        AsyncMock(return_value=SimpleNamespace(matches=[_match()])),
    )

    snippets = await retrieve("quais presentes a Abigail gosta?")

    assert calls["thread"] is True
    assert len(snippets) == 1
    assert snippets[0].text == "Abigail gosta de ametista"


@pytest.mark.asyncio
async def test_retrieve_returns_empty_without_matches(monkeypatch):
    monkeypatch.setattr("backend.rag.retrieval.embed", lambda query: [0.0])
    monkeypatch.setattr(
        "backend.db.pinecone_db.query_stardew_valley_content",
        AsyncMock(return_value=SimpleNamespace(matches=[])),
    )

    snippets = await retrieve("pergunta qualquer")

    assert snippets == []
