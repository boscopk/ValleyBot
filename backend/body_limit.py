"""Teto de tamanho do corpo das requisições (ASGI puro).

Sem isso o servidor aceitava qualquer tamanho: um POST de centenas de MB era
lido e parseado inteiro antes de qualquer validação. Recusa com 413 pelo
`Content-Length` e, quando ele não vem (chunked), contando os bytes enquanto
chegam. Fica DENTRO do CORS (adicionado antes dele em main.py), pro 413 ter os
headers de CORS e o navegador deixar o front ler a mensagem.
"""
from __future__ import annotations

import json

DEFAULT_MAX = 1 * 1024 * 1024  # JSON do app: o maior (import, 40 msgs) fica bem abaixo
AVATAR_MAX = 6 * 1024 * 1024  # 5 MB de imagem + overhead do multipart


def _limit_for(path: str) -> int:
    return AVATAR_MAX if path.endswith("/auth/avatar") else DEFAULT_MAX


class BodyLimitMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        limit = _limit_for(scope.get("path", ""))
        headers = dict(scope.get("headers") or [])
        raw_len = headers.get(b"content-length")
        if raw_len is not None:
            try:
                if int(raw_len) > limit:
                    return await _reject(send, limit)
            except ValueError:
                return await _reject(send, limit, status=400, msg="Content-Length inválido")

        # Sem Content-Length (chunked): conta enquanto chega. Ao estourar,
        # responde 413 daqui mesmo e diz pro app que o cliente desconectou —
        # levantar exceção não serve, o FastAPI transformaria em 400.
        received = 0
        started = False
        rejected = False

        async def limited_receive():
            nonlocal received, rejected
            if rejected:
                return {"type": "http.disconnect"}
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    rejected = True
                    if not started:
                        await _reject(send, limit)
                    return {"type": "http.disconnect"}
            return message

        async def guarded_send(message):
            nonlocal started
            if rejected:
                return  # já respondemos 413
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        await self.app(scope, limited_receive, guarded_send)


async def _reject(send, limit: int, status: int = 413, msg: str | None = None):
    detail = msg or f"Requisição grande demais (máximo de {limit // (1024 * 1024)} MB)"
    code = "too_large" if status == 413 else "invalid_input"
    body = json.dumps(
        {"detail": detail, "code": code, "retryable": False}, ensure_ascii=False
    ).encode()
    await send({
        "type": "http.response.start",
        "status": status,
        "headers": [
            (b"content-type", b"application/json; charset=utf-8"),
            (b"content-length", str(len(body)).encode()),
        ],
    })
    await send({"type": "http.response.body", "body": body})
