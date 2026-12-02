from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from backend.rag.retrieval import retrieve


def _match(text="Abigail gosta de ametista", score=0.9):
    return SimpleNamespace(metadata={"text": text, "title": "Abigail", "url": "https://wiki"}, score=score)


@pytest.mark.asyncio
async def test_retrieve_embeds_query_and_returns_snippets(monkeypatch):
    monkeypatch.setattr("backend.rag.retrieval.embed", AsyncMock(return_value=[0.1, 0.2, 0.3]))
    monkeypatch.setattr(
        "backend.db.pinecone_db.query_stardew_valley_content",
        AsyncMock(return_value=SimpleNamespace(matches=[_match()])),
    )

    snippets = await retrieve("quais presentes a Abigail gosta?")

    assert len(snippets) == 1
    assert snippets[0].text == "Abigail gosta de ametista"


@pytest.mark.asyncio
async def test_retrieve_returns_empty_without_matches(monkeypatch):
    monkeypatch.setattr("backend.rag.retrieval.embed", AsyncMock(return_value=[0.0]))
    monkeypatch.setattr(
        "backend.db.pinecone_db.query_stardew_valley_content",
        AsyncMock(return_value=SimpleNamespace(matches=[])),
    )

    snippets = await retrieve("pergunta qualquer")

    assert snippets == []
