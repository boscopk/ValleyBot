from unittest.mock import AsyncMock

import backend.chat.suggestions as suggestions_mod

SUGGESTIONS = "/api/v1/chat/suggestions"


def _reset_cache(monkeypatch):
    monkeypatch.setattr(suggestions_mod, "_cache", [])
    monkeypatch.setattr(suggestions_mod, "_cached_at", 0.0)


def test_suggestions_endpoint_returns_four(client, monkeypatch):
    _reset_cache(monkeypatch)
    pool = [f"Pergunta {i}?" for i in range(10)]
    fake_llm = AsyncMock()
    fake_llm.complete = AsyncMock(return_value="\n".join(pool))
    monkeypatch.setattr(suggestions_mod, "get_llm", lambda: fake_llm)

    r = client.get(SUGGESTIONS)
    assert r.status_code == 200
    body = r.json()["suggestions"]
    assert len(body) == 4
    assert all(s in pool for s in body)


def test_suggestions_cache_avoids_regenerating(client, monkeypatch):
    _reset_cache(monkeypatch)
    fake_llm = AsyncMock()
    fake_llm.complete = AsyncMock(return_value="A?\nB?\nC?\nD?")
    monkeypatch.setattr(suggestions_mod, "get_llm", lambda: fake_llm)

    client.get(SUGGESTIONS)
    client.get(SUGGESTIONS)
    assert fake_llm.complete.await_count == 1  # 2ª chamada usou o cache


def test_suggestions_falls_back_when_llm_fails(client, monkeypatch):
    _reset_cache(monkeypatch)

    def _boom():
        raise RuntimeError("sem chave configurada")

    monkeypatch.setattr(suggestions_mod, "get_llm", _boom)

    r = client.get(SUGGESTIONS)
    assert r.status_code == 200
    body = r.json()["suggestions"]
    assert len(body) == 4
    assert all(s in suggestions_mod._FALLBACK for s in body)


def test_suggestions_strips_numbering_and_bullets(monkeypatch):
    import asyncio

    _reset_cache(monkeypatch)
    fake_llm = AsyncMock()
    fake_llm.complete = AsyncMock(
        return_value="1. Pergunta A?\n- Pergunta B?\n* Pergunta C?\n2) Pergunta D?"
    )
    monkeypatch.setattr(suggestions_mod, "get_llm", lambda: fake_llm)

    pool = asyncio.run(suggestions_mod._regenerate())
    assert pool == ["Pergunta A?", "Pergunta B?", "Pergunta C?", "Pergunta D?"]
