"""Cliente mínimo da API de Orders do Mercado Pago (só o que o Pix precisa).

A API de Orders substituiu a de Payments (agora "legada") no Checkout
Transparente. Usa httpx direto em vez do SDK oficial: o SDK é síncrono e aqui
só precisamos de três coisas — criar uma order Pix, consultar uma order e
validar a assinatura do webhook.

Regra de segurança: o status de uma doação só muda a partir de `get_order()`,
ou seja, do que a API do MP responde com o nosso token. Nunca do corpo do
webhook nem do que o front manda.

Docs: https://www.mercadopago.com.br/developers/pt/docs/checkout-api-orders
"""
from __future__ import annotations

import hashlib
import hmac
from typing import Any

import httpx

from backend.config import settings

API_BASE = "https://api.mercadopago.com"
_TIMEOUT = httpx.Timeout(20.0)
# O MP não aceita Pix com validade menor que 30 minutos.
_MIN_PIX_MINUTES = 30

# Status da order no MP → status da nossa tabela.
_STATUS_MAP = {
    "processed": "completed",
    "created": "pending",
    "processing": "pending",
    "action_required": "pending",
    "failed": "failed",
    "canceled": "failed",
    "expired": "failed",
    "refunded": "refunded",
    "charged_back": "refunded",
}


class MercadoPagoError(RuntimeError):
    pass


def is_configured() -> bool:
    return bool(settings.MERCADOPAGO_ACCESS_TOKEN)


def map_status(order_status: str | None) -> str:
    return _STATUS_MAP.get((order_status or "").lower(), "pending")


def money(value: float) -> str:
    """A API de Orders recebe valores como string com 2 casas: "10.00"."""
    return f"{round(value, 2):.2f}"


def _headers(idempotency_key: str | None = None) -> dict[str, str]:
    h = {"Authorization": f"Bearer {settings.MERCADOPAGO_ACCESS_TOKEN}"}
    if idempotency_key:
        h["X-Idempotency-Key"] = idempotency_key
    return h


async def create_pix_order(
    *, amount: float, payer_email: str, donation_id: str, expires_in_minutes: int
) -> dict[str, Any]:
    """Cria a order Pix. `donation_id` vira external_reference e chave de idempotência.

    A URL do webhook não vai aqui: na API de Orders ela é configurada no painel
    do MP (Suas integrações → Webhooks, evento "Order").
    """
    value = money(amount)
    minutes = max(expires_in_minutes, _MIN_PIX_MINUTES)
    body: dict[str, Any] = {
        "type": "online",
        "processing_mode": "automatic",
        "external_reference": donation_id,
        "total_amount": value,
        "payer": {"email": payer_email},
        "transactions": {
            "payments": [
                {
                    "amount": value,
                    "payment_method": {"id": "pix", "type": "bank_transfer"},
                    "expiration_time": f"PT{minutes}M",
                }
            ]
        },
    }
    async with httpx.AsyncClient(base_url=API_BASE, timeout=_TIMEOUT) as client:
        r = await client.post("/v1/orders", json=body, headers=_headers(donation_id))
    if r.status_code >= 400:
        raise MercadoPagoError(f"criar order: HTTP {r.status_code}: {r.text[:300]}")
    return r.json()


async def get_order(order_id: str) -> dict[str, Any]:
    async with httpx.AsyncClient(base_url=API_BASE, timeout=_TIMEOUT) as client:
        r = await client.get(f"/v1/orders/{order_id}", headers=_headers())
    if r.status_code >= 400:
        raise MercadoPagoError(f"consultar order {order_id}: HTTP {r.status_code}")
    return r.json()


def _first_payment(order: dict[str, Any]) -> dict[str, Any]:
    payments = (order.get("transactions") or {}).get("payments") or []
    return payments[0] if payments else {}


def pix_data(order: dict[str, Any]) -> dict[str, Any]:
    """Extrai QR code, copia-e-cola, link e validade do Pix de uma order."""
    payment = _first_payment(order)
    method = payment.get("payment_method") or {}
    return {
        "qr_code": method.get("qr_code") or None,
        "qr_code_base64": method.get("qr_code_base64") or None,
        "ticket_url": method.get("ticket_url") or None,
        "expires_at": payment.get("date_of_expiration") or None,
    }


def paid_amount(order: dict[str, Any]) -> float:
    raw = order.get("total_paid_amount") or order.get("total_amount") or 0
    try:
        return float(raw)
    except (TypeError, ValueError):
        return 0.0


def verify_webhook_signature(
    *, x_signature: str | None, x_request_id: str | None, data_id: str | None, secret: str
) -> bool:
    """Valida o header x-signature do webhook (HMAC-SHA256, formato "ts=...,v1=...").

    Manifest do MP: "id:{data.id};request-id:{x-request-id};ts:{ts};", com data.id
    em minúsculas quando alfanumérico (caso dos ids de order, "ORD...").
    Partes ausentes são omitidas.
    """
    if not x_signature or not secret:
        return False
    parts = dict(
        p.strip().split("=", 1) for p in x_signature.split(",") if "=" in p
    )
    ts, v1 = parts.get("ts"), parts.get("v1")
    if not ts or not v1:
        return False

    manifest = ""
    if data_id:
        manifest += f"id:{data_id.lower()};"
    if x_request_id:
        manifest += f"request-id:{x_request_id};"
    manifest += f"ts:{ts};"

    expected = hmac.new(secret.encode(), manifest.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, v1)
