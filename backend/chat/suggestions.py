"""Sugestões de pergunta pra tela inicial do chat (antes de qualquer mensagem).

Geradas por LLM, mas **cacheadas em memória com TTL** — diferente do título do
chat (que só gera quando um usuário de verdade manda uma mensagem), essa tela
aparece pra todo mundo, inclusive visitante sem login, a cada carregamento.
Gerar na hora a cada visita reabriria o mesmo vetor de custo/abuso que o rate
limit do /chat/send existe pra evitar.

Suficiente pra 1 instância (cache em memória de processo). Se o backend
escalar pra várias instâncias, mover esse cache pra um lugar compartilhado
(ex.: tabela no Supabase) — mesmo aviso já vale pro rate_limit.py.
"""
from __future__ import annotations

import random
import re
import time
from threading import Lock

from backend.llm import get_llm

_TTL_SECONDS = 24 * 3600
_POOL_SIZE = 10
_PICK = 4

_cache: list[str] = []
_cached_at: float = 0.0
_lock = Lock()

_FALLBACK = [
    "Qual o presente favorito do Sebastian?",
    "Como maximizar o lucro no primeiro ano?",
    "Onde encontro rubis na mina?",
    "Qual a melhor isca pra pescar no inverno?",
    "Como ganhar corações com a Abigail?",
    "Vale a pena virar fazendeiro de animais?",
]


async def _regenerate() -> list[str]:
    raw = await get_llm().complete(
        system="Você ajuda a montar sugestões de pergunta pra um chatbot de Stardew Valley.",
        user=(
            f"Gere {_POOL_SIZE} perguntas curtas e variadas que um jogador iniciante de "
            "Stardew Valley faria pra um assistente do jogo, em PT-BR. Cubra temas "
            "diferentes (plantio, presentes/relacionamento com moradores, pesca, "
            "mineração, dinheiro, animais, festivais). Uma pergunta por linha, sem "
            "numeração, sem aspas, sem markdown, no máximo 10 palavras cada."
        ),
        max_tokens=300,
        temperature=0.9,
    )
    lines = [re.sub(r"^[\-\*\d.)]+\s*", "", ln).strip() for ln in raw.splitlines()]
    return [ln for ln in lines if ln][:_POOL_SIZE]


async def get_suggestions() -> list[str]:
    """4 sugestões, sorteadas de um pool regenerado no máx. 1x por dia."""
    global _cache, _cached_at
    now = time.monotonic()
    with _lock:
        stale = not _cache or (now - _cached_at) > _TTL_SECONDS

    if stale:
        try:
            pool = await _regenerate()
        except Exception as e:  # noqa: BLE001 — mantém o cache antigo (ou o fallback)
            print(f"[suggestions] erro ao gerar: {e}")
            pool = []
        with _lock:
            if pool:
                _cache = pool
                _cached_at = now
            elif not _cache:
                _cache = _FALLBACK
                _cached_at = now

    with _lock:
        pool = list(_cache)
    return random.sample(pool, min(_PICK, len(pool)))
