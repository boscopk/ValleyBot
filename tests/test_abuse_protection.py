"""Proteção contra abuso/DDoS barato: IPv6 por rede, memória do limitador,
teto global de visitantes, limites das rotas públicas e headers de segurança."""
from __future__ import annotations

import time
import uuid

import pytest
from fastapi import HTTPException

from backend import rate_limit
from backend.config import settings
from backend.rate_limit import SlidingWindowLimiter, ip_bucket


@pytest.fixture
def cf_ip(monkeypatch):
    monkeypatch.setattr(settings, "CLIENT_IP_HEADER", "cf-connecting-ip")
    return lambda ip: {"CF-Connecting-IP": ip}


# --------------------------------------------------------------------------- #
# IPv6
# --------------------------------------------------------------------------- #
def test_ipv6_same_home_network_shares_bucket():
    a = ip_bucket("2804:14c:5b80:8a1e:1111:2222:3333:4444")
    b = ip_bucket("2804:14c:5b80:8a1e:ffff:eeee:dddd:cccc")
    c = ip_bucket("2804:14c:5b80:8a1f::1")  # outra rede /64
    assert a == b == "2804:14c:5b80:8a1e::/64"
    assert c != a


def test_ipv4_and_mapped_and_garbage():
    assert ip_bucket("200.1.2.3") == "200.1.2.3"
    assert ip_bucket("::ffff:200.1.2.3") == "200.1.2.3"
    assert ip_bucket("unknown") == "unknown"


def test_rotating_ipv6_does_not_bypass_guest_limit(client, auth_as, mock_llm, cf_ip, monkeypatch):
    auth_as(None)
    lim = SlidingWindowLimiter("3/hour")
    monkeypatch.setattr(rate_limit, "guest_chat_limiter", lim)
    codes = [
        client.post(
            "/api/v1/chat/send",
            json={"message": "onde acho rubi?"},
            headers=cf_ip(f"2804:14c:5b80:8a1e::{i:x}"),
        ).status_code
        for i in range(1, 6)
    ]
    assert codes == [200, 200, 200, 429, 429]


# --------------------------------------------------------------------------- #
# Memória do limitador
# --------------------------------------------------------------------------- #
def test_expired_keys_are_swept(monkeypatch):
    lim = SlidingWindowLimiter("5/second")
    for i in range(1000):
        lim.check(f"ip:{i}")
    assert len(lim._hits) == 1000
    t = time.monotonic()
    monkeypatch.setattr(rate_limit.time, "monotonic", lambda: t + 120)
    lim.check("ip:novo")
    assert list(lim._hits) == ["ip:novo"]


def test_huge_dict_is_swept_immediately(monkeypatch):
    monkeypatch.setattr(rate_limit, "_SWEEP_AT_KEYS", 100)
    lim = SlidingWindowLimiter("5/second")
    lim._next_sweep = float("inf")  # mesmo sem ter passado o minuto
    t = time.monotonic()
    for i in range(150):
        lim._hits[f"velho:{i}"] = [t - 10]
    lim.check("ip:novo")
    assert list(lim._hits) == ["ip:novo"]


# --------------------------------------------------------------------------- #
# Teto global de visitantes
# --------------------------------------------------------------------------- #
@pytest.fixture
def small_global(monkeypatch):
    monkeypatch.setattr(rate_limit, "guest_global_minute", SlidingWindowLimiter("3/minute", detail="cheio"))
    monkeypatch.setattr(rate_limit, "guest_global_hour", SlidingWindowLimiter("100/hour", detail="cheio"))


def test_many_ips_hit_global_cap_but_logged_users_still_work(client, auth_as, mock_llm, mock_supabase, cf_ip, small_global):
    from tests.conftest import FAKE_USER

    auth_as(None)
    codes = [
        client.post("/api/v1/chat/send", json={"message": "onde acho rubi?"}, headers=cf_ip(f"200.0.0.{i}")).status_code
        for i in range(1, 6)
    ]
    assert codes == [200, 200, 200, 429, 429]
    r = client.post("/api/v1/chat/send", json={"message": "onde acho rubi?"}, headers=cf_ip("200.0.0.9"))
    assert r.status_code == 429 and r.json()["code"] == "rate_limited"
    assert int(r.headers["Retry-After"]) >= 1

    auth_as(FAKE_USER)
    assert client.post("/api/v1/chat/send", json={"message": "onde acho rubi?"}).status_code == 200


def test_global_rejection_does_not_eat_personal_quota(small_global):
    from starlette.requests import Request

    req = Request({"type": "http", "headers": [], "client": ("1.2.3.4", 1)})
    for _ in range(3):
        rate_limit.enforce_guest_chat_limit(req)
    with pytest.raises(HTTPException):
        rate_limit.enforce_guest_chat_limit(req)
    assert len(rate_limit.guest_chat_limiter._hits["guest_chat:1.2.3.4"]) == 3


def test_global_cap_is_recorded_in_telemetry(client, auth_as, mock_llm, small_global, monkeypatch):
    scopes = []
    monkeypatch.setattr(rate_limit.telemetry, "record_rate_limited", lambda s, **k: scopes.append(s))
    auth_as(None)
    for i in range(4):
        client.post("/api/v1/chat/send", json={"message": "onde acho rubi?"}, headers={"CF-Connecting-IP": f"9.9.9.{i}"})
    assert scopes == ["guest_global"]


# --------------------------------------------------------------------------- #
# Rotas públicas baratas
# --------------------------------------------------------------------------- #
def test_cancel_is_rate_limited(client, auth_as, mock_supabase, monkeypatch):
    monkeypatch.setattr(rate_limit, "cancel_limiter", SlidingWindowLimiter("3/minute"))
    auth_as(None)
    codes = [
        client.post("/api/v1/chat/cancel", json={"client_id": str(uuid.uuid4())}).status_code
        for _ in range(4)
    ]
    assert codes == [204, 204, 204, 429]


def test_donation_status_is_rate_limited(client, monkeypatch):
    monkeypatch.setattr(rate_limit, "donation_status_limiter", SlidingWindowLimiter("2/minute"))
    monkeypatch.setattr("backend.payments.routes.get_donation", _none)
    codes = [client.get(f"/api/v1/donations/{uuid.uuid4()}").status_code for _ in range(3)]
    assert codes == [404, 404, 429]


async def _none(*_a, **_k):
    return None


# --------------------------------------------------------------------------- #
# Headers
# --------------------------------------------------------------------------- #
def test_security_headers_on_api(client):
    for path in ("/health", "/api/v1/chat/suggestions-nao-existe"):
        h = client.get(path).headers
        assert h["x-content-type-options"] == "nosniff"
        assert h["x-frame-options"] == "DENY"
        assert h["referrer-policy"] == "no-referrer"
        assert "max-age" in h["strict-transport-security"]
        assert h["content-security-policy"].startswith("default-src 'none'")


def test_docs_keep_working_without_strict_csp(client):
    r = client.get("/docs")
    assert r.status_code == 200
    assert "content-security-policy" not in r.headers
    assert r.headers["x-content-type-options"] == "nosniff"


def test_cors_preflight_still_works_with_headers(client):
    origin = (settings.CORS_ORIGINS or ["http://localhost:3000"])[0]
    r = client.options(
        "/api/v1/chat/send",
        headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
    )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == origin
