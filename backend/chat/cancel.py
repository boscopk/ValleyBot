"""Cancelamento de envio ("Parar" no chat).

Cancelar no navegador só corta a conexão — o servidor seguiria gerando a
resposta (gastando cota de IA) e, logado, salvaria no histórico uma resposta
que a pessoa mandou parar. Por isso o front também chama `POST /chat/cancel`
com o `client_id` da mensagem, e aqui:

- a geração em andamento daquela mensagem é interrompida (`asyncio.Task.cancel`);
- o `client_id` fica marcado como cancelado por alguns minutos: se a resposta
  ficar pronta depois, ela é descartada em vez de salva.

Fica em memória do processo: o Render (plano atual) roda uma instância só. Com
várias instâncias, a marcação teria que ir pro banco.

A chave é (dono, client_id) — dono é o id do usuário, ou "guest" — então uma
pessoa não cancela a mensagem de outra (e o client_id é um uuid aleatório).
"""
from __future__ import annotations

import asyncio
import time
from typing import Awaitable, Optional, TypeVar

from backend.errors import AppError

T = TypeVar("T")

_TTL_SECONDS = 10 * 60
_cancelled: dict[tuple[str, str], float] = {}
_running: dict[tuple[str, str], asyncio.Task] = {}


class SendCancelled(AppError):
    def __init__(self) -> None:
        super().__init__(409, "cancelled", "Você cancelou esta mensagem.", retryable=False)


def _key(owner: Optional[str], client_id: str) -> tuple[str, str]:
    return (owner or "guest", client_id)


def _prune(now: float) -> None:
    for k in [k for k, exp in _cancelled.items() if exp < now]:
        _cancelled.pop(k, None)


def mark_cancelled(owner: Optional[str], client_id: str) -> bool:
    """Marca como cancelada e interrompe a geração, se estiver rodando.
    Devolve True se havia uma geração em andamento."""
    now = time.monotonic()
    _prune(now)
    key = _key(owner, client_id)
    _cancelled[key] = now + _TTL_SECONDS
    task = _running.get(key)
    if task and not task.done():
        task.cancel()
        return True
    return False


def is_cancelled(owner: Optional[str], client_id: Optional[str]) -> bool:
    if not client_id:
        return False
    exp = _cancelled.get(_key(owner, client_id))
    return exp is not None and exp >= time.monotonic()


async def run_cancellable(owner: Optional[str], client_id: Optional[str], coro: Awaitable[T]) -> T:
    """Roda `coro` de um jeito que `mark_cancelled` consegue interromper.
    Levanta SendCancelled se a mensagem foi (ou for) cancelada."""
    if not client_id:
        return await coro
    if is_cancelled(owner, client_id):
        if asyncio.iscoroutine(coro):
            coro.close()
        raise SendCancelled()
    key = _key(owner, client_id)
    task = asyncio.ensure_future(coro)
    _running[key] = task
    try:
        return await task
    except asyncio.CancelledError:
        # cancelado por nós (Parar) → 409; senão (servidor desligando) propaga
        if is_cancelled(owner, client_id):
            raise SendCancelled() from None
        raise
    finally:
        if _running.get(key) is task:
            _running.pop(key, None)


def _reset_for_tests() -> None:
    _cancelled.clear()
    _running.clear()
