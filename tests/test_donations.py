"""Doações via Pix (Mercado Pago). Tudo mockado: nem MP nem Supabase são chamados."""
from __future__ import annotations

import hashlib
import hmac
import uuid
from unittest.mock import AsyncMock

import pytest

from backend.config import settings
from backend.payments import mercadopago as mp
from backend.rate_limit import donation_limiter
from tests.conftest import FAKE_USER

PIX = "/api/v1/donations/pix"
WEBHOOK = "/api/v1/donations/webhook"
DONATION_ID = str(uuid.uuid4())

ORDER_ID = "ORD01JQ4S4KY8HWQ6NA5PXB65B3D3"


def _order(**over):
    """Order como a API de Orders devolve (formato da doc de Pix do MP)."""
    payment = {
        "id": "PAY01JQ4S4KY8HWQ6NA5PXB65B3D3",
        "amount": "10.00",
        "status": "action_required",
        "status_detail": "waiting_transfer",
        "date_of_expiration": "2026-12-02T15:30:00.000-03:00",
        "payment_method": {
            "id": "pix",
            "type": "bank_transfer",
            "qr_code": "00020126...pix-copia-e-cola",
            "qr_code_base64": "iVBORw0KGgo=",
            "ticket_url": "https://www.mercadopago.com.br/payments/123/ticket",
        },
    }
    order = {
        "id": ORDER_ID,
        "type": "online",
        "processing_mode": "automatic",
        "external_reference": DONATION_ID,
        "total_amount": "10.00",
        "status": "action_required",
        "status_detail": "waiting_transfer",
        "transactions": {"payments": [payment]},
    }
    order.update(over)
    return order


def _processed(**over):
    return _order(**{"status": "processed", "status_detail": "accredited", "total_paid_amount": "10.00", **over})


def _pending_row(**over):
    return {
        "id": DONATION_ID, "user_id": None, "amount": 10.0, "currency": "BRL",
        "status": "pending", "payment_method": "pix", "mp_order_id": ORDER_ID, **over,
    }


@pytest.fixture(autouse=True)
def mp_env(monkeypatch):
    monkeypatch.setattr(settings, "MERCADOPAGO_ACCESS_TOKEN", "TEST-token")
    monkeypatch.setattr(settings, "MERCADOPAGO_WEBHOOK_SECRET", None)
    monkeypatch.setattr(settings, "DONATION_MIN_AMOUNT", 1.0)
    monkeypatch.setattr(settings, "DONATION_MAX_AMOUNT", 1000.0)
    donation_limiter._hits.clear()
    yield
    donation_limiter._hits.clear()


@pytest.fixture
def db(monkeypatch):
    stubs = {
        "create_donation": AsyncMock(return_value={"id": DONATION_ID}),
        "get_donation": AsyncMock(return_value=_pending_row()),
        "update_donation": AsyncMock(side_effect=lambda _id, f: {**_pending_row(), **f}),
    }
    for name, mock in stubs.items():
        monkeypatch.setattr(f"backend.payments.routes.{name}", mock)
    return stubs


@pytest.fixture
def mp_api(monkeypatch):
    stubs = {
        "create_pix_order": AsyncMock(return_value=_order()),
        "get_order": AsyncMock(return_value=_processed()),
    }
    for name, mock in stubs.items():
        monkeypatch.setattr(mp, name, mock)
    return stubs


# --------------------------------------------------------------------------- #
# Criação do Pix
# --------------------------------------------------------------------------- #
def test_guest_creates_pix(client, auth_as, db, mp_api):
    auth_as(None)
    r = client.post(PIX, json={"amount": 10, "email": "visitante@example.com"})
    assert r.status_code == 201
    body = r.json()
    assert body["qr_code"].startswith("0002")
    assert body["qr_code_base64"]
    assert body["status"] == "pending"

    donation_id = body["donation_id"]
    db["create_donation"].assert_awaited_once_with(donation_id, None, 10.0)
    kwargs = mp_api["create_pix_order"].await_args.kwargs
    assert kwargs["payer_email"] == "visitante@example.com"
    assert kwargs["donation_id"] == donation_id
    saved = db["update_donation"].await_args.args[1]
    assert saved["mp_order_id"] == ORDER_ID


def test_guest_without_email_rejected(client, auth_as, db, mp_api):
    auth_as(None)
    r = client.post(PIX, json={"amount": 10})
    assert r.status_code == 422
    mp_api["create_pix_order"].assert_not_awaited()


def test_invalid_email_rejected(client, auth_as, db, mp_api):
    auth_as(None)
    assert client.post(PIX, json={"amount": 10, "email": "nao-e-email"}).status_code == 422


def test_logged_user_uses_account_email(client, auth_as, db, mp_api):
    auth_as(FAKE_USER)
    r = client.post(PIX, json={"amount": 25, "email": "outro@example.com"})
    assert r.status_code == 201
    assert mp_api["create_pix_order"].await_args.kwargs["payer_email"] == FAKE_USER["email"]
    assert db["create_donation"].await_args.args[1] == FAKE_USER["id"]


@pytest.mark.parametrize("amount", [0.5, 1000.01])
def test_amount_out_of_range(client, auth_as, db, mp_api, amount):
    auth_as(None)
    r = client.post(PIX, json={"amount": amount, "email": "a@example.com"})
    assert r.status_code == 422
    db["create_donation"].assert_not_awaited()


def test_not_configured_is_503(client, auth_as, db, mp_api, monkeypatch):
    monkeypatch.setattr(settings, "MERCADOPAGO_ACCESS_TOKEN", None)
    auth_as(None)
    r = client.post(PIX, json={"amount": 10, "email": "a@example.com"})
    assert r.status_code == 503


def test_mp_error_marks_failed(client, auth_as, db, mp_api):
    mp_api["create_pix_order"].side_effect = mp.MercadoPagoError("HTTP 400")
    auth_as(None)
    r = client.post(PIX, json={"amount": 10, "email": "a@example.com"})
    assert r.status_code == 502
    assert db["update_donation"].await_args.args[1] == {"status": "failed"}


def test_rate_limited(client, auth_as, db, mp_api, monkeypatch):
    monkeypatch.setattr(donation_limiter, "max_hits", 2)
    auth_as(None)
    payload = {"amount": 10, "email": "a@example.com"}
    assert client.post(PIX, json=payload).status_code == 201
    assert client.post(PIX, json=payload).status_code == 201
    r = client.post(PIX, json=payload)
    assert r.status_code == 429
    assert "Pix" in r.json()["detail"]


# --------------------------------------------------------------------------- #
# Consulta de status
# --------------------------------------------------------------------------- #
def test_status_refreshes_from_mp(client, db, mp_api):
    r = client.get(f"/api/v1/donations/{DONATION_ID}")
    assert r.status_code == 200
    assert r.json()["status"] == "completed"
    mp_api["get_order"].assert_awaited_once_with(ORDER_ID)


def test_status_amount_mismatch_stays_pending(client, db, mp_api):
    mp_api["get_order"].return_value = _processed(total_paid_amount="0.01")
    r = client.get(f"/api/v1/donations/{DONATION_ID}")
    assert r.json()["status"] == "pending"
    db["update_donation"].assert_not_awaited()


def test_status_other_donations_payment_ignored(client, db, mp_api):
    mp_api["get_order"].return_value = _processed(external_reference=str(uuid.uuid4()))
    r = client.get(f"/api/v1/donations/{DONATION_ID}")
    assert r.json()["status"] == "pending"


def test_status_completed_does_not_call_mp(client, db, mp_api):
    db["get_donation"].return_value = _pending_row(status="completed")
    r = client.get(f"/api/v1/donations/{DONATION_ID}")
    assert r.json()["status"] == "completed"
    mp_api["get_order"].assert_not_awaited()


def test_status_invalid_id_is_404(client, db, mp_api):
    assert client.get("/api/v1/donations/nao-e-uuid").status_code == 404
    db["get_donation"].assert_not_awaited()


def test_status_unknown_is_404(client, db, mp_api):
    db["get_donation"].return_value = None
    assert client.get(f"/api/v1/donations/{uuid.uuid4()}").status_code == 404


# --------------------------------------------------------------------------- #
# Webhook
# --------------------------------------------------------------------------- #
def _sign(secret: str, data_id: str, request_id: str, ts: str = "1700000000") -> str:
    manifest = f"id:{data_id};request-id:{request_id};ts:{ts};"
    v1 = hmac.new(secret.encode(), manifest.encode(), hashlib.sha256).hexdigest()
    return f"ts={ts},v1={v1}"


def test_webhook_updates_from_api_not_from_body(client, db, mp_api):
    # O corpo diz "processed", mas quem decide é a consulta ao MP.
    mp_api["get_order"].return_value = _order()
    r = client.post(
        f"{WEBHOOK}?data.id=ORD123&type=order",
        json={"type": "order", "action": "order.processed", "data": {"id": "ORD123", "status": "processed"}},
    )
    assert r.status_code == 200
    db["update_donation"].assert_not_awaited()


def test_webhook_approves(client, db, mp_api):
    r = client.post(f"{WEBHOOK}?data.id=ORD123&type=order", json={"type": "order", "data": {"id": "ORD123"}})
    assert r.status_code == 200
    assert db["update_donation"].await_args.args[1]["status"] == "completed"


def test_webhook_valid_signature(client, db, mp_api, monkeypatch):
    monkeypatch.setattr(settings, "MERCADOPAGO_WEBHOOK_SECRET", "segredo")
    r = client.post(
        f"{WEBHOOK}?data.id=ORD123&type=order",
        json={"type": "order", "data": {"id": "ORD123"}},
        headers={"x-signature": _sign("segredo", "ord123", "req-1"), "x-request-id": "req-1"},
    )
    assert r.status_code == 200
    mp_api["get_order"].assert_awaited_once()


@pytest.mark.parametrize("headers", [
    {},
    {"x-signature": "ts=1700000000,v1=deadbeef", "x-request-id": "req-1"},
    {"x-signature": _sign("outro-segredo", "ord123", "req-1"), "x-request-id": "req-1"},
])
def test_webhook_bad_signature_rejected(client, db, mp_api, monkeypatch, headers):
    monkeypatch.setattr(settings, "MERCADOPAGO_WEBHOOK_SECRET", "segredo")
    r = client.post(f"{WEBHOOK}?data.id=ORD123&type=order", json={"type": "order"}, headers=headers)
    assert r.status_code == 401
    mp_api["get_order"].assert_not_awaited()


def test_webhook_ignores_other_topics(client, db, mp_api):
    r = client.post(f"{WEBHOOK}?data.id=9&type=payment", json={"type": "payment"})
    assert r.status_code == 200
    mp_api["get_order"].assert_not_awaited()


def test_webhook_unknown_payment_is_200(client, db, mp_api):
    mp_api["get_order"].return_value = _processed(external_reference=None)
    r = client.post(f"{WEBHOOK}?data.id=ORD123&type=order", json={})
    assert r.status_code == 200
    db["update_donation"].assert_not_awaited()


def test_webhook_mp_down_asks_retry(client, db, mp_api):
    mp_api["get_order"].side_effect = mp.MercadoPagoError("HTTP 503")
    r = client.post(f"{WEBHOOK}?data.id=ORD123&type=order", json={})
    assert r.status_code == 500


# --------------------------------------------------------------------------- #
# Unidades do cliente do MP
# --------------------------------------------------------------------------- #
def test_signature_lowercases_alphanumeric_id():
    sig = _sign("s", "abc123", "r")
    assert mp.verify_webhook_signature(x_signature=sig, x_request_id="r", data_id="ABC123", secret="s")


@pytest.mark.parametrize("mp_status,ours", [
    ("processed", "completed"), ("action_required", "pending"), ("created", "pending"),
    ("processing", "pending"), ("failed", "failed"), ("canceled", "failed"),
    ("expired", "failed"), ("refunded", "refunded"), ("charged_back", "refunded"),
    (None, "pending"),
])
def test_status_map(mp_status, ours):
    assert mp.map_status(mp_status) == ours


def test_money_format():
    assert mp.money(10) == "10.00"
    assert mp.money(5.5) == "5.50"


def test_qr_image_fetched_when_missing_at_creation(client, auth_as, db, mp_api):
    created = _order()
    created["transactions"]["payments"][0]["payment_method"]["qr_code_base64"] = ""
    mp_api["create_pix_order"].return_value = created
    mp_api["get_order"].return_value = _order()
    auth_as(None)
    r = client.post(PIX, json={"amount": 10, "email": "a@example.com"})
    assert r.status_code == 201
    assert r.json()["qr_code_base64"] == "iVBORw0KGgo="
    mp_api["get_order"].assert_awaited_once_with(ORDER_ID)


async def test_create_order_body(monkeypatch):
    """Formato do POST /v1/orders: valores em string, Pix como bank_transfer."""
    sent = {}

    class _Resp:
        status_code = 201
        text = ""

        def json(self):
            return _order()

    class _Client:
        def __init__(self, **_kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_a):
            return False

        async def post(self, path, json, headers):
            sent.update(path=path, json=json, headers=headers)
            return _Resp()

    monkeypatch.setattr(mp.httpx, "AsyncClient", _Client)
    await mp.create_pix_order(amount=10, payer_email="a@example.com", donation_id=DONATION_ID, expires_in_minutes=10)
    body = sent["json"]
    assert sent["path"] == "/v1/orders"
    assert sent["headers"]["X-Idempotency-Key"] == DONATION_ID
    assert body["total_amount"] == "10.00"
    assert body["external_reference"] == DONATION_ID
    pay = body["transactions"]["payments"][0]
    assert pay["amount"] == "10.00"
    assert pay["payment_method"] == {"id": "pix", "type": "bank_transfer"}
    assert pay["expiration_time"] == "PT30M"  # mínimo do MP, mesmo pedindo 10
    assert "notification_url" not in body
