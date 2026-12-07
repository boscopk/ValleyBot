"""Formato de erro, falha do LLM e envio idempotente."""
import uuid
from unittest.mock import AsyncMock

import pytest
from fastapi import APIRouter

from backend.main import app
from backend.rate_limit import auth_chat_limiter, guest_chat_limiter
from tests.conftest import FAKE_USER

SEND = "/api/v1/chat/send"


@pytest.fixture(autouse=True)
def _reset():
    for lim in (auth_chat_limiter, guest_chat_limiter):
        lim._hits.clear()
    yield
    for lim in (auth_chat_limiter, guest_chat_limiter):
        lim._hits.clear()


@pytest.fixture
def broken_llm(monkeypatch):
    class _Down:
        name = "down"
        model = "x"

        async def complete(self, **_kw):
            raise RuntimeError("provider 503")

    monkeypatch.setattr("backend.chat.pipeline.get_llm", lambda: _Down())
    monkeypatch.setattr("backend.chat.pipeline.retrieve", AsyncMock(return_value=[]))


# ---- formato --------------------------------------------------------------


def test_validation_error_is_portuguese(client, auth_as):
    auth_as(None)
    r = client.post(SEND, json={"message": "a" * 2001})
    body = r.json()
    assert r.status_code == 422
    assert body["code"] == "invalid_input" and body["retryable"] is False
    assert body["detail"] == "Mensagem: pode ter no máximo 2000 caracteres"
    assert body["errors"][0]["field"] == "Mensagem"


def test_missing_field_is_portuguese(client, auth_as):
    auth_as(None)
    assert client.post(SEND, json={}).json()["detail"] == "Mensagem: é obrigatório"


def test_http_errors_get_code(client, auth_as, mock_supabase):
    auth_as(FAKE_USER)
    r = client.get("/api/v1/chat/messages/chat-de-outro")
    assert r.status_code == 403
    assert r.json() == {"detail": "Acesso negado a este chat", "code": "forbidden", "retryable": False}


def test_unexpected_exception_returns_json_with_error_id_and_cors(client, monkeypatch):
    router = APIRouter()

    @router.get("/__boom")
    async def boom():
        raise ZeroDivisionError("bug")

    app.include_router(router)
    try:
        r = client.get("/__boom", headers={"Origin": "http://localhost:5173"})
    finally:
        app.router.routes = [rt for rt in app.router.routes if getattr(rt, "path", "") != "/__boom"]
    body = r.json()
    assert r.status_code == 500
    assert body["code"] == "internal" and body["retryable"] is True
    assert body["error_id"] in body["detail"]
    assert "ZeroDivision" not in body["detail"]


def test_rate_limit_messages_differ_for_guest_and_logged(client, auth_as, mock_llm, mock_supabase, monkeypatch):
    monkeypatch.setattr(guest_chat_limiter, "max_hits", 1)
    auth_as(None)
    client.post(SEND, json={"message": "oi tudo bem"})
    g = client.post(SEND, json={"message": "oi tudo bem"}).json()
    assert g["code"] == "rate_limited" and "visitante" in g["detail"]

    monkeypatch.setattr(auth_chat_limiter, "max_hits", 1)
    auth_as(FAKE_USER)
    client.post(SEND, json={"message": "oi tudo bem"})
    u = client.post(SEND, json={"message": "oi tudo bem"}).json()
    assert u["code"] == "rate_limited" and "visitante" not in u["detail"]


# ---- LLM fora do ar -------------------------------------------------------


def test_llm_down_is_503_not_fake_answer(client, auth_as, broken_llm):
    auth_as(None)
    r = client.post(SEND, json={"message": "quais peixes tem no rio?"})
    assert r.status_code == 503
    assert r.json()["code"] == "llm_unavailable" and r.json()["retryable"] is True


def test_llm_down_saves_nothing_for_logged_user(client, auth_as, broken_llm, mock_supabase):
    auth_as(FAKE_USER)
    r = client.post(SEND, json={"message": "quais peixes tem no rio?"})
    assert r.status_code == 503
    mock_supabase["create_chat"].assert_not_awaited()
    mock_supabase["insert_messages"].assert_not_awaited()
    mock_supabase["update_chat"].assert_not_awaited()


def test_retrieval_down_still_answers(client, auth_as, monkeypatch):
    class _Ok:
        name = "ok"
        model = "x"

        async def complete(self, **_kw):
            return "resposta"

    monkeypatch.setattr("backend.chat.pipeline.get_llm", lambda: _Ok())
    monkeypatch.setattr("backend.chat.pipeline.retrieve", AsyncMock(side_effect=RuntimeError("pinecone")))
    auth_as(None)
    r = client.post(SEND, json={"message": "quais peixes tem no rio?"})
    assert r.status_code == 200 and r.json()["response"] == "resposta"


def test_llm_timeout_falls_back(monkeypatch):
    import asyncio

    from backend.llm import _FallbackLLM, _TimeoutLLM
    from backend.llm.base import LLMProvider

    class _Slow(LLMProvider):
        name = "slow"

        async def complete(self, **_kw):
            await asyncio.sleep(5)
            return "tarde demais"

    class _Fast(LLMProvider):
        name = "fast"

        async def complete(self, **_kw):
            return "rápida"

    monkeypatch.setattr("backend.llm.settings.LLM_TIMEOUT_SECONDS", 0.05)
    llm = _FallbackLLM(_TimeoutLLM(_Slow()), _TimeoutLLM(_Fast()))
    assert asyncio.run(llm.complete(system="s", user="u")) == "rápida"


# ---- envio idempotente ----------------------------------------------------


def test_send_saves_question_and_answer_in_one_insert_with_client_id(client, auth_as, mock_llm, mock_supabase):
    auth_as(FAKE_USER)
    cid = str(uuid.uuid4())
    r = client.post(SEND, json={"message": "como pescar?", "client_id": cid})
    assert r.status_code == 200
    mock_supabase["insert_messages"].assert_awaited_once()
    turns = mock_supabase["insert_messages"].await_args.args[2]
    assert turns[0] == {"role": "user", "content": "como pescar?", "client_id": cid}
    assert turns[1]["role"] == "assistant"


def test_resend_returns_saved_answer_without_llm(client, auth_as, mock_supabase, monkeypatch):
    auth_as(FAKE_USER)
    llm = AsyncMock()
    monkeypatch.setattr("backend.chat.pipeline.get_llm", lambda: llm)
    monkeypatch.setattr(auth_chat_limiter, "max_hits", 1)
    auth_chat_limiter.check(f"auth_chat:{FAKE_USER['id']}")  # limite já estourado
    mock_supabase["get_exchange_by_client_id"].return_value = {"chat_id": "chat-9", "response": "já salva"}
    r = client.post(SEND, json={"message": "como pescar?", "client_id": str(uuid.uuid4())})
    assert r.status_code == 200
    assert r.json() == {
        "response": "já salva", "chat_id": "chat-9", "guest": False, "suggest_mods": [],
    }
    llm.complete.assert_not_called()
    mock_supabase["insert_messages"].assert_not_awaited()


def test_concurrent_duplicate_discards_new_chat_and_returns_winner(client, auth_as, mock_llm, mock_supabase):
    auth_as(FAKE_USER)
    mock_supabase["insert_messages"].return_value = "duplicate"
    mock_supabase["get_exchange_by_client_id"].side_effect = [None, {"chat_id": "chat-7", "response": "da outra"}]
    r = client.post(SEND, json={"message": "como pescar?", "client_id": str(uuid.uuid4())})
    assert r.json()["chat_id"] == "chat-7"
    mock_supabase["delete_chat"].assert_awaited_once_with("chat-1")


def test_save_failure_rolls_back_new_chat(client, auth_as, mock_llm, mock_supabase):
    auth_as(FAKE_USER)
    mock_supabase["insert_messages"].return_value = "error"
    r = client.post(SEND, json={"message": "como pescar?"})
    assert r.status_code == 503 and r.json()["code"] == "db_unavailable"
    mock_supabase["delete_chat"].assert_awaited_once_with("chat-1")


def test_existing_chat_last_message_only_updated_after_success(client, auth_as, mock_llm, mock_supabase):
    auth_as(FAKE_USER)
    mock_supabase["get_user_chats"].return_value = [{"id": "chat-1"}]
    mock_supabase["insert_messages"].return_value = "error"
    r = client.post(SEND, json={"message": "e no inverno?", "chat_id": "chat-1"})
    assert r.status_code == 503
    mock_supabase["update_chat"].assert_not_awaited()
    mock_supabase["delete_chat"].assert_not_awaited()  # chat antigo nunca é apagado


def test_invalid_client_id_is_422(client, auth_as):
    auth_as(FAKE_USER)
    r = client.post(SEND, json={"message": "oi tudo", "client_id": "123"})
    assert r.status_code == 422 and r.json()["detail"] == "Id da mensagem: formato inválido"
