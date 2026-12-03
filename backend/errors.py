"""Formato único de erro da API.

Todo erro sai como JSON:

    {"detail": "<mensagem em PT-BR pro usuário>", "code": "<estável>",
     "retryable": true|false, "error_id": "<só em erro inesperado>"}

- `detail` continua existindo (compatível com o que o front já lia) e é
  sempre uma frase pronta pra mostrar, nunca um stack trace nem texto em inglês.
- `code` é o que o front usa pra decidir o que fazer (não muda com o texto).
- `retryable` diz se tentar de novo pode dar certo (o front faz retry
  automático e mostra "Tentar de novo" só nesses).
- `error_id` aparece em erro inesperado: o log do servidor tem o traceback com
  o mesmo id, e o usuário pode mandar esse código no feedback.

Erro inesperado é tratado por `ErrorBoundaryMiddleware`, que fica DENTRO do
CORS. O handler padrão do Starlette pra exceção não tratada roda fora do CORS:
a resposta saía sem `Access-Control-Allow-Origin`, o navegador escondia o
status do front e o usuário via "falha de rede" em vez do erro de verdade.
"""
from __future__ import annotations

import json
import traceback
import uuid
from typing import Any, Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

# código padrão por status, quando a rota não diz um específico
_DEFAULT_CODES: dict[int, tuple[str, bool]] = {
    400: ("invalid_input", False),
    401: ("unauthorized", False),
    403: ("forbidden", False),
    404: ("not_found", False),
    405: ("method_not_allowed", False),
    413: ("too_large", False),
    422: ("invalid_input", False),
    429: ("rate_limited", True),
    500: ("internal", True),
    502: ("upstream_error", True),
    503: ("unavailable", True),
    504: ("timeout", True),
}


class AppError(StarletteHTTPException):
    """HTTPException com `code` e `retryable` explícitos."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        *,
        retryable: bool = False,
        headers: Optional[dict[str, str]] = None,
    ) -> None:
        super().__init__(status_code=status_code, detail=message, headers=headers)
        self.code = code
        self.retryable = retryable


def db_error(action: str) -> AppError:
    """Falha ao ler/gravar no banco (Supabase fora do ar, rede, timeout). É
    temporária quase sempre, então retryable."""
    return AppError(
        503,
        "db_unavailable",
        f"Não conseguimos {action} agora — nosso banco de dados não respondeu. "
        "Tente de novo em alguns segundos.",
        retryable=True,
    )


def error_body(status: int, detail: Any, code: Optional[str] = None, retryable: Optional[bool] = None) -> dict:
    default_code, default_retry = _DEFAULT_CODES.get(status, ("error", status >= 500))
    return {
        "detail": detail,
        "code": code or default_code,
        "retryable": default_retry if retryable is None else retryable,
    }


# ---- 422 em PT-BR ------------------------------------------------------------

_FIELD_LABELS = {
    "message": "Mensagem",
    "content": "Texto da mensagem",
    "history": "Histórico da conversa",
    "messages": "Conversa",
    "role": "Autor da mensagem",
    "chat_id": "Conversa",
    "client_id": "Id da mensagem",
    "import_id": "Id da conversa",
    "username": "Nome de usuário",
    "bio": "Bio",
    "avatar_url": "Foto",
    "title": "Título",
    "type": "Tipo",
    "amount": "Valor",
    "email": "E-mail",
    "file": "Arquivo",
    "status": "Status",
}


def _label(loc: tuple) -> str:
    # loc = ("body", "history", 3, "content") → usa o último nome de campo
    names = [p for p in loc if isinstance(p, str) and p not in ("body", "query", "path", "header")]
    return _FIELD_LABELS.get(names[-1], names[-1]) if names else "Requisição"


def _reason(err: dict) -> str:
    t = err.get("type", "")
    ctx = err.get("ctx") or {}
    if t == "missing":
        return "é obrigatório"
    if t == "string_too_short":
        n = ctx.get("min_length")
        return "não pode ficar vazio" if n == 1 else f"precisa ter pelo menos {n} caracteres"
    if t == "string_too_long":
        return f"pode ter no máximo {ctx.get('max_length')} caracteres"
    if t == "too_short":
        return f"precisa ter pelo menos {ctx.get('min_length')} itens"
    if t == "too_long":
        return f"pode ter no máximo {ctx.get('max_length')} itens"
    if t in ("literal_error", "enum"):
        return f"valor inválido (aceitos: {ctx.get('expected', '')})".replace("'", "")
    if t.startswith("uuid"):
        return "formato inválido"
    if t.startswith("url"):
        return "precisa ser um link válido"
    if t in ("greater_than", "greater_than_equal"):
        return f"precisa ser no mínimo {ctx.get('ge', ctx.get('gt'))}"
    if t in ("less_than", "less_than_equal"):
        return f"pode ser no máximo {ctx.get('le', ctx.get('lt'))}"
    if t == "value_error":
        # nossos validadores já escrevem em PT-BR ("Value error, <msg>")
        msg = str(err.get("msg", ""))
        return msg.split(", ", 1)[1] if msg.startswith("Value error, ") else msg
    if t in ("json_invalid", "model_attributes_type", "dict_type"):
        return "não é um JSON válido"
    if t.endswith("_type") or t.endswith("_parsing"):
        return "tem o tipo errado"
    return "inválido"


def translate_validation(errors: list[dict]) -> list[dict]:
    return [
        {"field": _label(tuple(e.get("loc", ()))), "message": f"{_label(tuple(e.get('loc', ())))}: {_reason(e)}"}
        for e in errors
    ]


# ---- handlers ----------------------------------------------------------------


async def _http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    body = error_body(
        exc.status_code,
        exc.detail,
        getattr(exc, "code", None),
        getattr(exc, "retryable", None),
    )
    return JSONResponse(body, status_code=exc.status_code, headers=getattr(exc, "headers", None))


async def _validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    items = translate_validation(exc.errors())
    body = error_body(422, items[0]["message"] if items else "Requisição inválida", "invalid_input", False)
    body["errors"] = items
    return JSONResponse(body, status_code=422)


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(StarletteHTTPException, _http_exception_handler)
    app.add_exception_handler(RequestValidationError, _validation_handler)


class ErrorBoundaryMiddleware:
    """Pega exceção não tratada e devolve 500 no formato padrão, com error_id.
    Adicionado antes do CORS em main.py → fica por dentro dele."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        started = False

        async def tracking_send(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, receive, tracking_send)
        except Exception:  # noqa: BLE001
            error_id = uuid.uuid4().hex[:8].upper()
            print(f"[error] {error_id} {scope.get('method')} {scope.get('path')}\n{traceback.format_exc()}")
            if started:
                raise
            body = error_body(
                500,
                f"Algo deu errado do nosso lado (código {error_id}). Tente de novo; "
                "se continuar, mande esse código pelo \"Enviar feedback\".",
                "internal",
                True,
            )
            body["error_id"] = error_id
            raw = json.dumps(body, ensure_ascii=False).encode()
            await send({
                "type": "http.response.start",
                "status": 500,
                "headers": [
                    (b"content-type", b"application/json; charset=utf-8"),
                    (b"content-length", str(len(raw)).encode()),
                ],
            })
            await send({"type": "http.response.body", "body": raw})
