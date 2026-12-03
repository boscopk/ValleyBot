"""Botão "Parar": POST /chat/cancel interrompe a geração e não deixa nada salvo."""
import asyncio
import uuid
from unittest.mock import AsyncMock

import httpx
import pytest

from backend.chat import cancel
from backend.main import app
from backend.rate_limit import auth_chat_limiter, guest_chat_limiter
from tests.conftest import FAKE_USER

SEND = "/api/v1/chat/send"
CANCEL = "/api/v1/chat/cancel"


@pytest.fixture(autouse=True)
def _reset():
    cancel._reset_for_tests()
    for lim in (auth_chat_limiter, guest_chat_limiter):
        lim._hits.clear()
    yield
    cancel._reset_for_tests()


@pytest.fixture
def slow_llm(monkeypatch):
    """LLM que só responde quando o teste libera — e conta se foi interrompido."""
    state = {"started": None, "release": None, "interrupted": False}

    class _Slow:
        name = "slow"
        model = "x"

        async def complete(self, **_kw):
            state["started"].set()
            try:
                await state["release"].wait()
            except asyncio.CancelledError:
                state["interrupted"] = True
                raise
            return "resposta lenta"

    monkeypatch.setattr("backend.chat.pipeline.get_llm", lambda: _Slow())
    monkeypatch.setattr("backend.chat.pipeline.retrieve", AsyncMock(return_value=[]))
    return state


def _run(coro):
    return asyncio.run(coro)


async def _send_and_cancel(state, *, cancel_before_release=True):
    state["started"], state["release"] = asyncio.Event(), asyncio.Event()
    cid = str(uuid.uuid4())
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        send = asyncio.create_task(c.post(SEND, json={"message": "quais peixes tem no rio?", "client_id": cid}))
        await asyncio.wait_for(state["started"].wait(), 5)
        r_cancel = await c.post(CANCEL, json={"client_id": cid})
        if not cancel_before_release:
            state["release"].set()
        r_send = await asyncio.wait_for(send, 5)
    return r_send, r_cancel


def test_cancel_interrupts_generation_and_saves_nothing(auth_as, slow_llm, mock_supabase):
    auth_as(FAKE_USER)
    r_send, r_cancel = _run(_send_and_cancel(slow_llm))
    assert r_cancel.status_code == 204
    assert r_send.status_code == 409
    assert r_send.json()["code"] == "cancelled"
    assert slow_llm["interrupted"] is True  # parou de gastar IA
    mock_supabase["insert_messages"].assert_not_awaited()
    mock_supabase["create_chat"].assert_not_awaited()


def test_cancel_for_guest_interrupts_too(auth_as, slow_llm, mock_supabase):
    auth_as(None)
    r_send, r_cancel = _run(_send_and_cancel(slow_llm))
    assert r_cancel.status_code == 204
    assert r_send.status_code == 409
    assert slow_llm["interrupted"] is True
    mock_supabase["delete_exchange_by_client_id"].assert_not_awaited()  # visitante não tem nada salvo


def test_cancel_after_saved_deletes_exchange(client, auth_as, mock_llm, mock_supabase):
    auth_as(FAKE_USER)
    cid = str(uuid.uuid4())
    assert client.post(SEND, json={"message": "oi", "client_id": cid}).status_code == 200
    mock_supabase["delete_exchange_by_client_id"].return_value = "chat-1"
    r = client.post(CANCEL, json={"client_id": cid})
    assert r.status_code == 204
    mock_supabase["delete_exchange_by_client_id"].assert_awaited_once_with("user-123", cid)


def test_send_after_cancel_is_refused_without_llm(client, auth_as, mock_supabase, monkeypatch):
    auth_as(FAKE_USER)
    llm = AsyncMock()
    monkeypatch.setattr("backend.chat.routes.generate_response", llm)
    cid = str(uuid.uuid4())
    client.post(CANCEL, json={"client_id": cid})
    r = client.post(SEND, json={"message": "oi", "client_id": cid})
    assert r.status_code == 409
    llm.assert_not_awaited()


def test_cancel_only_affects_own_messages(client, auth_as, mock_llm, mock_supabase):
    cid = str(uuid.uuid4())
    auth_as({**FAKE_USER, "id": "outra-pessoa"})
    client.post(CANCEL, json={"client_id": cid})
    auth_as(FAKE_USER)
    r = client.post(SEND, json={"message": "oi", "client_id": cid})
    assert r.status_code == 200  # cancelamento de outra conta não vale pra esta
    mock_supabase["delete_exchange_by_client_id"].assert_awaited_once_with("outra-pessoa", cid)


def test_cancel_arriving_during_save_rolls_back(client, auth_as, mock_llm, mock_supabase):
    auth_as(FAKE_USER)
    cid = str(uuid.uuid4())

    async def insert_then_cancel(*_a, **_k):
        cancel.mark_cancelled("user-123", cid)  # o /cancel chegou bem nessa hora
        return "ok"

    mock_supabase["insert_messages"].side_effect = insert_then_cancel
    r = client.post(SEND, json={"message": "oi", "client_id": cid})
    assert r.status_code == 409
    mock_supabase["delete_exchange_by_client_id"].assert_awaited_once_with("user-123", cid)
    mock_supabase["update_user_stats"].assert_not_awaited()


def test_cancel_requires_valid_client_id(client, auth_as):
    auth_as(FAKE_USER)
    r = client.post(CANCEL, json={"client_id": "nao-e-uuid"})
    assert r.status_code == 422


def test_cancel_db_failure_is_503(client, auth_as, mock_supabase):
    auth_as(FAKE_USER)
    mock_supabase["delete_exchange_by_client_id"].side_effect = RuntimeError("down")
    r = client.post(CANCEL, json={"client_id": str(uuid.uuid4())})
    assert r.status_code == 503
    assert r.json()["code"] == "db_unavailable"
