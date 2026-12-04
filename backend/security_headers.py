"""Headers de segurança em toda resposta da API (ASGI puro).

O front (Vercel) já manda os dele (vercel.json); a API não mandava nenhum.
Pra uma API JSON o efeito é pequeno, mas custa nada e fecha o básico:
- nosniff: o navegador não "adivinha" que um JSON é HTML/script;
- frame DENY + CSP frame-ancestors: nada da API abre dentro de iframe;
- CSP "default-src 'none'": se uma resposta fosse aberta como página, não
  carrega nem executa nada (fora do /docs, que precisa dos scripts do Swagger);
- no-referrer e HSTS (2 anos; o Render já é só HTTPS).
"""
from __future__ import annotations

_COMMON = [
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"no-referrer"),
    (b"strict-transport-security", b"max-age=63072000; includeSubDomains"),
]
_CSP = (b"content-security-policy", b"default-src 'none'; frame-ancestors 'none'")
_DOCS = ("/docs", "/redoc", "/openapi.json")


class SecurityHeadersMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        extra = list(_COMMON)
        if not scope.get("path", "").startswith(_DOCS):
            extra.append(_CSP)

        async def _send(message):
            if message["type"] == "http.response.start":
                present = {k.lower() for k, _ in message.get("headers", [])}
                message["headers"] = list(message.get("headers", [])) + [
                    (k, v) for k, v in extra if k not in present
                ]
            await send(message)

        await self.app(scope, receive, _send)
