"""Eventos de uso pro painel admin (tabela `usage_events`).

Um evento por pergunta no chat (visitante ou logado) e um por bloqueio de
rate limit. Guarda só metadados: quem (visitante/logado), qual LLM respondeu,
se caiu no fallback, erro, tempo, e o melhor score da busca na base.

Privacidade: nunca guarda IP. O texto da pergunta (cortado em 500 caracteres)
só é guardado quando:
- é uma pergunta do jogo e a busca não achou nada relevante (score abaixo de
  RAG_GAP_SCORE) — as "lacunas da base" que o admin usa pra decidir o que
  ingerir;
- ou o pipeline classificou como "conversa" (sobre o bot/o chat) ou "fora" do
  tema — pro filtro do painel, separando isso das lacunas reais.
Junto vai `search_query`, a pergunta como foi buscada (reescrita com o contexto
da conversa).

A gravação é fire-and-forget: roda em segundo plano e nunca atrasa nem quebra
a resposta do chat.
"""
from __future__ import annotations

import asyncio
from contextvars import ContextVar
from typing import Any, Optional

from backend.config import settings

_QUESTION_MAX_CHARS = 500

# Dados da pergunta em andamento (preenchidos pelo pipeline via note()).
_current: ContextVar[Optional[dict[str, Any]]] = ContextVar("usage_current", default=None)
# Último LLM que respondeu de fato (o wrapper de fallback anota aqui).
_last_llm: ContextVar[Optional[dict[str, Any]]] = ContextVar("usage_last_llm", default=None)

_pending: set[asyncio.Task] = set()


def begin() -> dict[str, Any]:
    ev: dict[str, Any] = {}
    _current.set(ev)
    return ev


def note(**fields: Any) -> None:
    ev = _current.get()
    if ev is not None:
        ev.update(fields)


def set_llm_used(provider: str, used_fallback: bool) -> None:
    _last_llm.set({"llm_provider": provider, "used_fallback": used_fallback})


def pop_llm_used() -> Optional[dict[str, Any]]:
    v = _last_llm.get()
    _last_llm.set(None)
    return v


def _insert(row: dict[str, Any]) -> None:
    from backend.db.supabase import get_supabase

    get_supabase().table("usage_events").insert(row).execute()


async def _write(row: dict[str, Any]) -> None:
    try:
        await asyncio.to_thread(_insert, row)
    except Exception as e:  # noqa: BLE001 — telemetria nunca derruba o chat
        print(f"[telemetry] falha ao gravar evento: {e}")


def _schedule(row: dict[str, Any]) -> None:
    if not settings.USAGE_EVENTS_ENABLED:
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    task = loop.create_task(_write(row))
    _pending.add(task)
    task.add_done_callback(_pending.discard)


def build_chat_row(
    ev: dict[str, Any], *, question: str, is_guest: bool, user_id: Optional[str], latency_ms: int
) -> dict[str, Any]:
    score = ev.get("rag_top_score")
    kind = ev.get("question_kind")  # None = não deu pra classificar (trata como jogo)
    low_context = (
        not ev.get("greeting")
        and not ev.get("error")
        and kind in (None, "jogo")
        and (score is None or score < settings.RAG_GAP_SCORE)
    )
    keep_text = low_context or (
        kind in ("conversa", "fora") and not ev.get("greeting") and not ev.get("error")
    )
    search = (ev.get("search_query") or "").strip()
    row = {
        "event": "chat",
        "is_guest": is_guest,
        "user_id": user_id,
        "llm_provider": ev.get("llm_provider"),
        "used_fallback": ev.get("used_fallback"),
        "error": bool(ev.get("error")),
        "latency_ms": latency_ms,
        "rag_top_score": score,
        "rag_top_title": ev.get("rag_top_title"),
        "low_context": low_context,
        "question": (question or "")[:_QUESTION_MAX_CHARS] if keep_text else None,
        "question_kind": kind,
        "search_query": search[:_QUESTION_MAX_CHARS] if keep_text and search else None,
    }
    # Só manda a coluna quando há mod: até a migration 0012 rodar, um INSERT com
    # coluna desconhecida falharia e a métrica de todo mundo se perderia.
    if ev.get("mods"):
        row["mods"] = list(ev["mods"])
    return row


def record_chat(
    ev: dict[str, Any], *, question: str, is_guest: bool, user_id: Optional[str], latency_ms: int
) -> None:
    _schedule(build_chat_row(ev, question=question, is_guest=is_guest, user_id=user_id, latency_ms=latency_ms))


def record_rate_limited(scope: str, *, is_guest: bool, user_id: Optional[str] = None) -> None:
    _schedule({"event": "rate_limited", "scope": scope, "is_guest": is_guest, "user_id": user_id})
