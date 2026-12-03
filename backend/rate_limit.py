"""Rate limiting mínimo, em memória (janela deslizante por chave).

Suficiente para 1 instância e para conter abuso de visitante no /chat/send.
Se o backend escalar para várias instâncias, trocar por um limitador com Redis.

IP do visitante: `client_ip()` lê o header configurado em CLIENT_IP_HEADER.
Medido em produção (Render atrás do Cloudflare, dez/2026): o uvicorn do Render
já resolve `request.client.host` pela ponta ESQUERDA do X-Forwarded-For, que o
visitante controla — mandar "X-Forwarded-For: 6.6.6.6" furava o limite. O
CF-Connecting-IP é preenchido pelo Cloudflare e ele recusa requisição que tenta
forjá-lo, então produção usa CLIENT_IP_HEADER=cf-connecting-ip. A opção
"x-forwarded-for" (com XFF_TRUSTED_HOPS contado pela direita) fica pra outros
ambientes; no Render a cadeia é "cliente, cloudflare, proxy interno" (hops=3).
"""
from __future__ import annotations

import threading
import time

from fastapi import HTTPException, Request, status

from backend import telemetry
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


guest_chat_limiter = SlidingWindowLimiter(
    settings.GUEST_RATE_LIMIT,
    detail=(
        "Você atingiu o limite de perguntas de visitante por hora. "
        "Crie uma conta grátis pra continuar agora, ou espere um pouco."
    ),
)
auth_chat_limiter = SlidingWindowLimiter(
    settings.AUTH_RATE_LIMIT,
    detail="Você mandou muitas perguntas na última hora. Espere um pouco e tente de novo.",
)
feedback_limiter = SlidingWindowLimiter(
    settings.FEEDBACK_RATE_LIMIT,
    detail="Muitos feedbacks enviados. Tente de novo mais tarde.",
)
donation_limiter = SlidingWindowLimiter(
    settings.DONATION_RATE_LIMIT,
    detail="Muitas cobranças Pix geradas. Tente de novo mais tarde.",
)
avatar_limiter = SlidingWindowLimiter(
    settings.AVATAR_RATE_LIMIT,
    detail="Muitas trocas de foto. Tente de novo mais tarde.",
)
chat_import_limiter = SlidingWindowLimiter(
    settings.CHAT_IMPORT_RATE_LIMIT,
    detail="Muitas conversas importadas. Tente de novo mais tarde.",
)


def client_ip(request: Request) -> str:
    """IP do visitante, conforme CLIENT_IP_HEADER (vazio = conexão direta)."""
    header = settings.CLIENT_IP_HEADER
    peer = request.client.host if request.client else "unknown"
    if not header:
        return peer

    raw = request.headers.get(header, "")
    if header == "x-forwarded-for":
        hops = [h.strip() for h in raw.split(",") if h.strip()]
        n = settings.XFF_TRUSTED_HOPS
        if len(hops) >= n >= 1:
            return hops[-n]
        return peer

    value = raw.split(",")[0].strip()
    return value or peer


def enforce_guest_chat_limit(request: Request) -> None:
    try:
        guest_chat_limiter.check(f"guest_chat:{client_ip(request)}")
    except HTTPException:
        telemetry.record_rate_limited("guest_chat", is_guest=True)
        raise


def enforce_auth_chat_limit(user_id: str) -> None:
    try:
        auth_chat_limiter.check(f"auth_chat:{user_id}")
    except HTTPException:
        telemetry.record_rate_limited("auth_chat", is_guest=False, user_id=user_id)
        raise


def enforce_feedback_limit(request: Request, user_id: str | None) -> None:
    key = f"feedback:user:{user_id}" if user_id else f"feedback:ip:{client_ip(request)}"
    try:
        feedback_limiter.check(key)
    except HTTPException:
        telemetry.record_rate_limited("feedback", is_guest=not user_id, user_id=user_id)
        raise


def enforce_donation_limit(request: Request) -> None:
    try:
        donation_limiter.check(f"donation:{client_ip(request)}")
    except HTTPException:
        telemetry.record_rate_limited("donation", is_guest=True)
        raise


def enforce_chat_import_limit(user_id: str) -> None:
    try:
        chat_import_limiter.check(f"chat_import:{user_id}")
    except HTTPException:
        telemetry.record_rate_limited("chat_import", is_guest=False, user_id=user_id)
        raise


def enforce_avatar_limit(user_id: str) -> None:
    try:
        avatar_limiter.check(f"avatar:{user_id}")
    except HTTPException:
        telemetry.record_rate_limited("avatar", is_guest=False, user_id=user_id)
        raise
