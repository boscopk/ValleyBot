"""Resolução do IP do visitante atrás de proxy (base do rate limit por IP)."""
from __future__ import annotations

import pytest
from starlette.requests import Request

from backend.config import settings
from backend.rate_limit import client_ip


def _req(headers: dict[str, str], peer: str = "10.0.0.1") -> Request:
    scope = {
        "type": "http",
        "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
        "client": (peer, 1234),
    }
    return Request(scope)


@pytest.fixture
def cfg(monkeypatch):
    def _set(header: str, hops: int = 1):
        monkeypatch.setattr(settings, "CLIENT_IP_HEADER", header)
        monkeypatch.setattr(settings, "XFF_TRUSTED_HOPS", hops)
    return _set


def test_default_uses_peer(cfg):
    cfg("")
    assert client_ip(_req({"x-forwarded-for": "1.2.3.4"})) == "10.0.0.1"


def test_xff_takes_rightmost_not_spoofable_left(cfg):
    cfg("x-forwarded-for", 1)
    # visitante forjou "6.6.6.6"; o proxy acrescentou o IP real no fim
    assert client_ip(_req({"x-forwarded-for": "6.6.6.6, 200.1.2.3"})) == "200.1.2.3"


def test_xff_with_two_trusted_hops(cfg):
    cfg("x-forwarded-for", 2)
    assert client_ip(_req({"x-forwarded-for": "6.6.6.6, 200.1.2.3, 172.16.0.9"})) == "200.1.2.3"


def test_xff_shorter_than_hops_falls_back_to_peer(cfg):
    cfg("x-forwarded-for", 2)
    assert client_ip(_req({"x-forwarded-for": "200.1.2.3"})) == "10.0.0.1"


def test_named_header(cfg):
    cfg("cf-connecting-ip")
    assert client_ip(_req({"cf-connecting-ip": "200.1.2.3"})) == "200.1.2.3"


def test_named_header_missing_falls_back_to_peer(cfg):
    cfg("cf-connecting-ip")
    assert client_ip(_req({})) == "10.0.0.1"


def test_distinct_visitors_get_distinct_limits(cfg, client, auth_as, mock_llm, monkeypatch):
    """Dois visitantes atrás do mesmo proxy não dividem o mesmo limite."""
    from backend.rate_limit import guest_chat_limiter

    cfg("x-forwarded-for", 1)
    monkeypatch.setattr(guest_chat_limiter, "max_hits", 1)
    guest_chat_limiter._hits.clear()
    auth_as(None)
    send = lambda ip: client.post(  # noqa: E731
        "/api/v1/chat/send", json={"message": "oi, como pesco?"}, headers={"x-forwarded-for": ip}
    )
    assert send("200.0.0.1").status_code == 200
    assert send("200.0.0.2").status_code == 200
    assert send("200.0.0.1").status_code == 429
    guest_chat_limiter._hits.clear()


def test_cf_header_ignores_spoofed_xff(cfg):
    """Cenário medido em produção: o visitante forja o XFF, o Cloudflare não deixa forjar o CF-Connecting-IP."""
    cfg("cf-connecting-ip")
    req = _req(
        {"x-forwarded-for": "6.6.6.6,177.105.75.24, 172.71.146.175, 10.198.176.22",
         "cf-connecting-ip": "177.105.75.24"},
        peer="6.6.6.6",  # o uvicorn do Render já resolve o peer pela ponta forjável
    )
    assert client_ip(req) == "177.105.75.24"


def test_render_chain_with_three_hops(cfg):
    cfg("x-forwarded-for", 3)
    xff = "6.6.6.6,177.105.75.24, 172.71.146.175, 10.198.176.22"
    assert client_ip(_req({"x-forwarded-for": xff})) == "177.105.75.24"
