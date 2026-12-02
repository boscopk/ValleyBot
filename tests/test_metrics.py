"""Agregações do painel admin (funções puras, sem banco)."""
from __future__ import annotations

from datetime import datetime, timezone

from backend.admin import metrics

NOW = datetime(2026, 12, 2, 15, 0, tzinfo=timezone.utc)  # 12:00 em Brasília


def test_window_start_is_brasilia_midnight():
    # 3 dias incluindo hoje → começa 30/11 00:00 BRT = 30/11 03:00 UTC
    assert metrics.window_start(3, NOW) == datetime(2026, 11, 30, 3, 0, tzinfo=timezone.utc)


def test_usage_series_buckets_by_brasilia_day():
    events = [
        {"event": "chat", "is_guest": True, "created_at": "2026-12-02T14:00:00+00:00"},
        {"event": "chat", "is_guest": False, "created_at": "2026-12-02T14:00:00+00:00"},
        # 01:30 UTC do dia 2 ainda é dia 1 em Brasília
        {"event": "chat", "is_guest": True, "created_at": "2026-12-02T01:30:00Z"},
        {"event": "rate_limited", "is_guest": True, "created_at": "2026-12-02T14:00:00Z"},
    ]
    profiles = [{"created_at": "2026-12-01T12:00:00Z"}]
    donations = [
        {"status": "completed", "amount": 5, "updated_at": "2026-12-02T12:00:00Z"},
        {"status": "pending", "amount": 50, "updated_at": "2026-12-02T12:00:00Z"},
    ]
    out = metrics.usage_series(days=2, events=events, profiles=profiles, donations=donations, now=NOW)
    day1, day2 = out["series"]
    assert day1["date"] == "2026-12-01" and day2["date"] == "2026-12-02"
    assert day1["guest_questions"] == 1 and day1["new_users"] == 1
    assert day2["guest_questions"] == 1 and day2["user_questions"] == 1
    assert day2["donations_paid"] == 1 and day2["donations_amount"] == 5.0
    assert out["totals"]["guest_questions"] == 2


def test_ai_health():
    events = [
        {"event": "chat", "llm_provider": "groq", "used_fallback": False, "latency_ms": 1000},
        {"event": "chat", "llm_provider": "groq", "used_fallback": False, "latency_ms": 3000},
        {"event": "chat", "llm_provider": "gemini", "used_fallback": True, "latency_ms": 9000},
        {"event": "chat", "error": True, "latency_ms": 20000},
        {"event": "chat", "low_context": True, "llm_provider": "groq", "latency_ms": 2000},
        {"event": "rate_limited", "scope": "guest_chat"},
        {"event": "rate_limited", "scope": "guest_chat"},
        {"event": "rate_limited", "scope": "donation"},
    ]
    out = metrics.ai_health(days=7, events=events)
    assert out["total_questions"] == 5
    assert out["by_provider"] == {"groq": 3, "gemini": 1}
    assert out["fallback_count"] == 1 and out["fallback_rate"] == 0.25
    assert out["error_count"] == 1 and out["error_rate"] == 0.2
    assert out["latency_avg_ms"] == 3750  # erro fora da média
    assert out["low_context_count"] == 1
    assert out["rate_limited"] == {"guest_chat": 2, "donation": 1}


def test_ai_health_empty():
    out = metrics.ai_health(days=7, events=[])
    assert out["total_questions"] == 0 and out["latency_avg_ms"] is None and out["fallback_rate"] == 0.0


def test_donations_summary():
    rows = [
        {"status": "completed", "amount": 10, "user_id": "u1", "updated_at": "2026-11-10T12:00:00Z"},
        {"status": "completed", "amount": 5, "user_id": None, "updated_at": "2026-12-01T12:00:00Z"},
        {"status": "pending", "amount": 20, "user_id": None},
        {"status": "failed", "amount": 1, "user_id": None},
    ]
    out = metrics.donations_summary(rows)
    assert out["generated"] == 4 and out["paid"] == 2
    assert out["conversion_rate"] == 0.5
    assert out["paid_amount"] == 15.0 and out["avg_ticket"] == 7.5
    assert out["guest_paid"] == 1 and out["user_paid"] == 1
    assert out["by_status"] == {"completed": 2, "pending": 1, "failed": 1}
    assert out["by_month"] == [
        {"month": "2026-11", "paid": 1, "amount": 10.0},
        {"month": "2026-12", "paid": 1, "amount": 5.0},
    ]


def test_knowledge_gaps_only_low_context_with_text():
    events = [
        {"event": "chat", "low_context": True, "question": "velha", "created_at": "2026-12-01T00:00:00Z"},
        {"event": "chat", "low_context": True, "question": "nova", "created_at": "2026-12-02T00:00:00Z"},
        {"event": "chat", "low_context": False, "question": None, "created_at": "2026-12-02T00:00:00Z"},
    ]
    gaps = metrics.knowledge_gaps(events, limit=10)
    assert [g["question"] for g in gaps] == ["nova", "velha"]
    assert metrics.knowledge_gaps(events, limit=1)[0]["question"] == "nova"
