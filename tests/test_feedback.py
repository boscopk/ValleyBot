"""POST /api/v1/feedback — aberto a visitante, com validação e rate limit."""
from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from backend.rate_limit import feedback_limiter
from tests.conftest import FAKE_USER

URL = "/api/v1/feedback"
OK = {"type": "bug", "title": "Resposta cortada", "content": "A resposta parou no meio da pesca."}


@pytest.fixture(autouse=True)
def _clean_limiter():
    feedback_limiter._hits.clear()
    yield
    feedback_limiter._hits.clear()


@pytest.fixture
def user_log(monkeypatch):
    # O mock_supabase guarda os stubs pelo nome curto, e "create_user_log" existe
    # em vários módulos; aqui o mock é o do módulo de feedback, explicitamente.
    mock = AsyncMock(return_value={})
    monkeypatch.setattr("backend.feedback.routes.create_user_log", mock)
    return mock


def test_guest_can_send(client, auth_as, mock_supabase, user_log):
    auth_as(None)
    r = client.post(URL, json=OK)
    assert r.status_code == 201
    kwargs = mock_supabase["create_user_feedback"].await_args.kwargs
    assert kwargs["user_id"] is None
    user_log.assert_not_awaited()


def test_logged_user_is_linked(client, auth_as, mock_supabase, user_log):
    auth_as(FAKE_USER)
    assert client.post(URL, json=OK).status_code == 201
    assert mock_supabase["create_user_feedback"].await_args.kwargs["user_id"] == FAKE_USER["id"]
    user_log.assert_awaited_once_with(FAKE_USER["id"], "create_feedback")


@pytest.mark.parametrize("body", [
    {"type": "bug", "content": "curto"},                        # < 10
    {"type": "bug", "content": "x" * 1001},                     # > 1000
    {"type": "bug", "title": "t" * 81, "content": "conteúdo ok aqui"},
    {"type": "spam", "content": "conteúdo ok aqui"},            # tipo inválido
])
def test_validation(client, auth_as, mock_supabase, body):
    auth_as(None)
    assert client.post(URL, json=body).status_code == 422
    mock_supabase["create_user_feedback"].assert_not_awaited()


def test_guest_rate_limited_by_ip(client, auth_as, mock_supabase, monkeypatch):
    monkeypatch.setattr(feedback_limiter, "max_hits", 2)
    auth_as(None)
    assert client.post(URL, json=OK).status_code == 201
    assert client.post(URL, json=OK).status_code == 201
    r = client.post(URL, json=OK)
    assert r.status_code == 429 and "feedback" in r.json()["detail"].lower()


def test_logged_limit_is_per_user_not_ip(client, auth_as, mock_supabase, monkeypatch):
    monkeypatch.setattr(feedback_limiter, "max_hits", 1)
    auth_as(None)
    assert client.post(URL, json=OK).status_code == 201
    auth_as(FAKE_USER)  # mesmo IP, mas outra chave
    assert client.post(URL, json=OK).status_code == 201


def test_db_failure_is_500(client, auth_as, mock_supabase):
    mock_supabase["create_user_feedback"].return_value = None
    auth_as(None)
    assert client.post(URL, json=OK).status_code == 500
