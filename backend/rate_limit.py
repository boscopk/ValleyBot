"""Rate limiting mínimo, em memória (janela deslizante por chave).

Suficiente para 1 instância e para conter abuso de visitante no /chat/send.
Se o backend escalar para várias instâncias, trocar por um limitador com Redis.
"""
from __future__ import annotations

import threading
import time

from fastapi import HTTPException, Request, status

from backend.config import settings


def _parse_limit(spec: str) -> tuple[int, int]:
    """'20/hour' -> (20, 3600). Aceita second|minute|hour|day."""
    n, _, unit = spec.partition("/")
    seconds = {"second": 1, "minute": 60, "hour": 3600, "day": 86400}
    return int(n), seconds.get(unit.strip().lower().rstrip("s"), 3600)


class SlidingWindowLimiter:
    def __init__(
        self,
        spec: str,
        detail: str = "Muitas mensagens. Faça login para continuar ou tente mais tarde.",
    ) -> None:
        self.max_hits, self.window = _parse_limit(spec)
        self.detail = detail
        self._hits: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window
        with self._lock:
            hits = [t for t in self._hits.get(key, ()) if t > cutoff]
            if len(hits) >= self.max_hits:
                retry = int(hits[0] + self.window - now) + 1
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=self.detail,
                    headers={"Retry-After": str(retry)},
                )
            hits.append(now)
            self._hits[key] = hits


guest_chat_limiter = SlidingWindowLimiter(settings.GUEST_RATE_LIMIT)
auth_chat_limiter = SlidingWindowLimiter(settings.AUTH_RATE_LIMIT)
donation_limiter = SlidingWindowLimiter(
    settings.DONATION_RATE_LIMIT,
    detail="Muitas cobranças Pix geradas. Tente de novo mais tarde.",
)


def enforce_guest_chat_limit(request: Request) -> None:
    client = request.client.host if request.client else "unknown"
    guest_chat_limiter.check(f"guest_chat:{client}")


def enforce_auth_chat_limit(user_id: str) -> None:
    auth_chat_limiter.check(f"auth_chat:{user_id}")


def enforce_donation_limit(request: Request) -> None:
    client = request.client.host if request.client else "unknown"
    donation_limiter.check(f"donation:{client}")
