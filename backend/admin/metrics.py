"""Agregações do painel admin, em Python puro sobre as linhas já buscadas.

O volume do ValleyBot é pequeno (milhares de eventos por mês), então buscar as
linhas da janela e agregar aqui é mais simples que manter views/RPCs no banco.
Se crescer muito, mover estas contas pra SQL (views ou funções no Supabase).

Datas são agrupadas no horário de Brasília (UTC-3; sem horário de verão desde 2019).
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any, Iterable

BRT = timezone(timedelta(hours=-3))


def _parse(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _local_day(ts: str | None) -> date | None:
    dt = _parse(ts)
    return dt.astimezone(BRT).date() if dt else None


def window_start(days: int, now: datetime | None = None) -> datetime:
    """Meia-noite (Brasília) de `days - 1` dias atrás, em UTC — inclui hoje."""
    now = (now or datetime.now(timezone.utc)).astimezone(BRT)
    start = datetime.combine(now.date() - timedelta(days=days - 1), datetime.min.time(), BRT)
    return start.astimezone(timezone.utc)


def _pct(part: int | float, whole: int | float) -> float:
    return round(part / whole, 4) if whole else 0.0


def _percentile(values: list[int], p: float) -> int | None:
    if not values:
        return None
    s = sorted(values)
    k = max(0, min(len(s) - 1, int(round(p * (len(s) - 1)))))
    return s[k]


# --------------------------------------------------------------------------- #
# Uso ao longo do tempo
# --------------------------------------------------------------------------- #
def usage_series(
    *,
    days: int,
    events: Iterable[dict[str, Any]],
    profiles: Iterable[dict[str, Any]],
    donations: Iterable[dict[str, Any]],
    now: datetime | None = None,
) -> dict[str, Any]:
    start = window_start(days, now).astimezone(BRT).date()
    buckets: dict[date, dict[str, Any]] = {
        start + timedelta(days=i): {
            "guest_questions": 0, "user_questions": 0, "new_users": 0,
            "donations_paid": 0, "donations_amount": 0.0,
        }
        for i in range(days)
    }

    for e in events:
        if e.get("event") != "chat":
            continue
        b = buckets.get(_local_day(e.get("created_at")))
        if b is not None:
            b["guest_questions" if e.get("is_guest") else "user_questions"] += 1

    for p in profiles:
        b = buckets.get(_local_day(p.get("created_at")))
        if b is not None:
            b["new_users"] += 1

    for d in donations:
        if d.get("status") != "completed":
            continue
        b = buckets.get(_local_day(d.get("updated_at") or d.get("created_at")))
        if b is not None:
            b["donations_paid"] += 1
            b["donations_amount"] = round(b["donations_amount"] + float(d.get("amount") or 0), 2)

    series = [{"date": day.isoformat(), **vals} for day, vals in sorted(buckets.items())]
    totals = {
        k: (round(sum(r[k] for r in series), 2) if k == "donations_amount" else sum(r[k] for r in series))
        for k in ("guest_questions", "user_questions", "new_users", "donations_paid", "donations_amount")
    }
    return {"days": days, "series": series, "totals": totals}


# --------------------------------------------------------------------------- #
# Saúde da IA
# --------------------------------------------------------------------------- #
def ai_health(*, days: int, events: Iterable[dict[str, Any]]) -> dict[str, Any]:
    chats = [e for e in events if e.get("event") == "chat"]
    limited = [e for e in events if e.get("event") == "rate_limited"]
    answered = [e for e in chats if e.get("llm_provider")]  # exclui cumprimento e erro antes do LLM

    latencies = [int(e["latency_ms"]) for e in chats if e.get("latency_ms") is not None and not e.get("error")]
    fallbacks = sum(1 for e in answered if e.get("used_fallback"))
    errors = sum(1 for e in chats if e.get("error"))
    low_ctx = sum(1 for e in chats if e.get("low_context"))

    return {
        "days": days,
        "total_questions": len(chats),
        "by_provider": dict(Counter(e["llm_provider"] for e in answered).most_common()),
        "fallback_count": fallbacks,
        "fallback_rate": _pct(fallbacks, len(answered)),
        "error_count": errors,
        "error_rate": _pct(errors, len(chats)),
        "latency_avg_ms": round(sum(latencies) / len(latencies)) if latencies else None,
        "latency_p95_ms": _percentile(latencies, 0.95),
        "low_context_count": low_ctx,
        "low_context_rate": _pct(low_ctx, len(chats)),
        "rate_limited": dict(Counter(e.get("scope") or "?" for e in limited)),
    }


# --------------------------------------------------------------------------- #
# Doações
# --------------------------------------------------------------------------- #
def donations_summary(donations: Iterable[dict[str, Any]]) -> dict[str, Any]:
    rows = list(donations)
    paid = [d for d in rows if d.get("status") == "completed"]
    amount = round(sum(float(d.get("amount") or 0) for d in paid), 2)

    by_month: dict[str, dict[str, Any]] = defaultdict(lambda: {"paid": 0, "amount": 0.0})
    for d in paid:
        day = _local_day(d.get("updated_at") or d.get("created_at"))
        if day:
            m = by_month[day.strftime("%Y-%m")]
            m["paid"] += 1
            m["amount"] = round(m["amount"] + float(d.get("amount") or 0), 2)

    return {
        "generated": len(rows),
        "paid": len(paid),
        "conversion_rate": _pct(len(paid), len(rows)),
        "paid_amount": amount,
        "avg_ticket": round(amount / len(paid), 2) if paid else 0.0,
        "guest_paid": sum(1 for d in paid if not d.get("user_id")),
        "user_paid": sum(1 for d in paid if d.get("user_id")),
        "by_status": dict(Counter(d.get("status") or "?" for d in rows)),
        "by_month": [{"month": k, **v} for k, v in sorted(by_month.items())],
    }


# --------------------------------------------------------------------------- #
# Lacunas da base
# --------------------------------------------------------------------------- #
def _gap_kind(e: dict[str, Any]) -> str | None:
    """'gap' (lacuna real), 'conversa', 'fora' — ou None (não entra na lista)."""
    if e.get("event") != "chat" or not e.get("question"):
        return None
    kind = e.get("question_kind")
    if kind in ("conversa", "fora"):
        return kind
    return "gap" if e.get("low_context") else None


def knowledge_gaps(
    events: Iterable[dict[str, Any]], limit: int, kind: str = "gap"
) -> list[dict[str, Any]]:
    """Perguntas pro painel "Lacunas da base". `kind`: gap (padrão), conversa,
    fora ou all. Eventos de antes da classificação (question_kind null) que
    eram lacuna continuam aparecendo como gap, marcados `classified: false`."""
    gaps = []
    for e in events:
        k = _gap_kind(e)
        if k is None or (kind != "all" and k != kind):
            continue
        gaps.append(
            {
                "created_at": e.get("created_at"),
                "question": e.get("question"),
                "rag_top_score": e.get("rag_top_score"),
                "rag_top_title": e.get("rag_top_title"),
                "is_guest": bool(e.get("is_guest")),
                "kind": k,
                "classified": e.get("question_kind") is not None,
                "search_query": e.get("search_query"),
            }
        )
    gaps.sort(key=lambda g: g["created_at"] or "", reverse=True)
    return gaps[:limit]
