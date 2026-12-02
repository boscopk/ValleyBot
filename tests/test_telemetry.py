"""Eventos de uso: o que é gravado (e o que nunca é)."""
from __future__ import annotations

import asyncio

import pytest

from backend import telemetry
from backend.config import settings
from backend.rag.retrieval import Snippet
from backend.rate_limit import guest_chat_limiter


@pytest.fixture
def captured(monkeypatch):
    """Captura a linha no momento do agendamento (determinístico, sem esperar a task)."""
    rows: list[dict] = []
    monkeypatch.setattr(settings, "USAGE_EVENTS_ENABLED", True)
    original = telemetry._schedule

    def _capture(row):
        rows.append(row)
        monkeypatch.setattr(telemetry, "_insert", lambda _r: None)
        original(row)

    monkeypatch.setattr(telemetry, "_schedule", _capture)
    return rows


def _row(ev, question="como pesco enguia?"):
    return telemetry.build_chat_row(ev, question=question, is_guest=True, user_id=None, latency_ms=10)


def test_good_match_does_not_store_question(monkeypatch):
    monkeypatch.setattr(settings, "RAG_GAP_SCORE", 0.38)
    row = _row({"rag_top_score": 0.5, "llm_provider": "groq"})
    assert row["low_context"] is False and row["question"] is None


def test_gap_stores_truncated_question(monkeypatch):
    monkeypatch.setattr(settings, "RAG_GAP_SCORE", 0.38)
    row = _row({"rag_top_score": 0.2}, question="x" * 900)
    assert row["low_context"] is True and len(row["question"]) == 500


def test_greeting_and_error_are_not_gaps():
    assert _row({"greeting": True})["low_context"] is False
    assert _row({"error": True})["low_context"] is False


def test_no_ip_in_rows():
    row = _row({"rag_top_score": 0.1})
    assert not any("ip" in k for k in row)


def test_chat_records_event_with_provider_and_score(client, auth_as, monkeypatch, captured):
    class _LLM:
        name = "groq"

        async def complete(self, **_kw):
            return "resposta"

    snippets = [Snippet(text="t", title="Rubi", url="u", source="wiki", score=0.45)]

    async def _retrieve(_q):
        return snippets

    monkeypatch.setattr("backend.chat.pipeline.get_llm", lambda: _LLM())
    monkeypatch.setattr("backend.chat.pipeline.retrieve", _retrieve)
    auth_as(None)
    assert client.post("/api/v1/chat/send", json={"message": "onde acho rubi?"}).status_code == 200

    (row,) = captured
    assert row["event"] == "chat" and row["is_guest"] is True
    assert row["llm_provider"] == "groq" and row["used_fallback"] is False
    assert row["rag_top_score"] == 0.45 and row["rag_top_title"] == "Rubi"
    assert row["question"] is None and row["latency_ms"] >= 0


def test_fallback_provider_is_recorded():
    from backend.llm import _FallbackLLM

    class _Bad:
        name = "groq"
        model = "x"

        async def complete(self, **_kw):
            raise RuntimeError("503")

    class _Good:
        name = "gemini"
        model = "x"

        async def complete(self, **_kw):
            return "ok"

    async def run():
        telemetry.pop_llm_used()
        await _FallbackLLM(_Bad(), _Good()).complete(system="s", user="u")
        return telemetry.pop_llm_used()

    assert asyncio.run(run()) == {"llm_provider": "gemini", "used_fallback": True}


def test_rate_limit_hit_recorded(client, auth_as, mock_llm, monkeypatch, captured):
    monkeypatch.setattr(guest_chat_limiter, "max_hits", 1)
    guest_chat_limiter._hits.clear()
    auth_as(None)
    client.post("/api/v1/chat/send", json={"message": "oi tudo bem com a fazenda?"})
    assert client.post("/api/v1/chat/send", json={"message": "de novo aqui"}).status_code == 429
    assert {"event": "rate_limited", "scope": "guest_chat", "is_guest": True, "user_id": None} in captured
    guest_chat_limiter._hits.clear()


def test_disabled_schedules_nothing(monkeypatch):
    called: list = []
    monkeypatch.setattr(settings, "USAGE_EVENTS_ENABLED", False)

    async def run():
        monkeypatch.setattr(telemetry, "_write", lambda row: called.append(row))
        telemetry.record_rate_limited("guest_chat", is_guest=True)

    asyncio.run(run())
    assert called == []
