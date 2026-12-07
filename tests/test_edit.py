"""Editar pergunta já enviada: POST /chat/edit troca a pergunta, apaga o que vinha
depois e só mexe no banco depois que a resposta nova existe."""
import asyncio
import uuid
from unittest.mock import AsyncMock

import httpx
import pytest

from backend.chat import cancel
from backend.chat.pipeline import AnswerUnavailable
from backend.main import app
from backend.rate_limit import auth_chat_limiter
from tests.conftest import FAKE_USER

EDIT = "/api/v1/chat/edit"
CANCEL = "/api/v1/chat/cancel"

CHAT = [
    {"id": "m1", "role": "user", "content": "quais peixes tem no rio?", "client_id": "c1"},
    {"id": "m2", "role": "assistant", "content": "Sardinha, perca..."},
    {"id": "m3", "role": "user", "content": "e no lago?", "client_id": None},
    {"id": "m4", "role": "assistant", "content": "Carpa, achigã..."},
    {"id": "m5", "role": "user", "content": "e no mar?", "client_id": "c5"},
    {"id": "m6", "role": "assistant", "content": "Atum, sardinha..."},
]


@pytest.fixture(autouse=True)
def _reset():
    cancel._reset_for_tests()
    auth_chat_limiter._hits.clear()
    yield
    cancel._reset_for_tests()


@pytest.fixture
def chat(mock_supabase):
    mock_supabase["get_user_chats"].return_value = [{"id": "chat-1"}]
    mock_supabase["get_chat_messages"].return_value = CHAT
    return mock_supabase


@pytest.fixture
def llm(monkeypatch):
    m = AsyncMock(return_value="resposta nova")
    monkeypatch.setattr("backend.chat.routes.generate_response", m)
    return m


def _body(**kw):
    return {"chat_id": "chat-1", "message": "e no esgoto?", "client_id": str(uuid.uuid4()), **kw}


@pytest.mark.parametrize(
    "target, history_len",
    [({"message_id": "m5"}, 4), ({"message_id": "m3"}, 2), ({"message_id": "m1"}, 0)],
    ids=["ultima", "meio", "primeira"],
)
def test_edit_uses_only_history_before_and_replaces_tail(client, auth_as, chat, llm, target, history_len):
    auth_as(FAKE_USER)
    body = _body(**target)
    r = client.post(EDIT, json=body)
    assert r.status_code == 200, r.text
    assert r.json() == {
        "response": "resposta nova", "chat_id": "chat-1", "guest": False, "suggest_mods": [],
    }
    history = llm.await_args.kwargs["history"]
    assert len(history) == history_len
    assert all(t["content"] != "e no mar?" for t in history)  # IA não "lembra" do que foi apagado
    chat["replace_chat_tail"].assert_awaited_once_with(
        "user-123", "chat-1", target["message_id"], body["client_id"], "e no esgoto?", "resposta nova"
    )


def test_edit_by_client_id_of_message_sent_this_session(client, auth_as, chat, llm):
    auth_as(FAKE_USER)
    r = client.post(EDIT, json=_body(target_client_id=None, message_id=None) | {"target_client_id": str(uuid.UUID(int=5))})
    assert r.status_code == 404  # client_id que não está na conversa
    CHAT_WITH_UUID = [dict(m) for m in CHAT]
    cid = str(uuid.uuid4())
    CHAT_WITH_UUID[4]["client_id"] = cid
    chat["get_chat_messages"].return_value = CHAT_WITH_UUID
    r = client.post(EDIT, json=_body(target_client_id=cid))
    assert r.status_code == 200
    assert chat["replace_chat_tail"].await_args.args[2] == "m5"


def test_llm_failure_leaves_db_untouched(client, auth_as, chat, monkeypatch):
    auth_as(FAKE_USER)
    monkeypatch.setattr(
        "backend.chat.routes.generate_response", AsyncMock(side_effect=AnswerUnavailable())
    )
    r = client.post(EDIT, json=_body(message_id="m3"))
    assert r.status_code == 503
    assert r.json()["code"] == "llm_unavailable"
    chat["replace_chat_tail"].assert_not_awaited()


def test_stop_during_edit_leaves_db_untouched(auth_as, chat, monkeypatch):
    auth_as(FAKE_USER)
    started, release = asyncio.Event(), asyncio.Event()

    async def slow(*_a, **_k):
        started.set()
        await release.wait()
        return "tarde demais"

    monkeypatch.setattr("backend.chat.routes.generate_response", slow)
    body = _body(message_id="m3")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            edit = asyncio.create_task(c.post(EDIT, json=body))
            await asyncio.wait_for(started.wait(), 5)
            r_cancel = await c.post(CANCEL, json={"client_id": body["client_id"]})
            return await asyncio.wait_for(edit, 5), r_cancel

    r_edit, r_cancel = asyncio.run(go())
    assert r_cancel.status_code == 204
    assert r_edit.status_code == 409
    chat["replace_chat_tail"].assert_not_awaited()


def test_cannot_edit_other_users_chat(client, auth_as, mock_supabase, llm):
    auth_as(FAKE_USER)
    mock_supabase["get_user_chats"].return_value = []  # chat-1 não é desta conta
    r = client.post(EDIT, json=_body(message_id="m3"))
    assert r.status_code == 403
    llm.assert_not_awaited()
    mock_supabase["replace_chat_tail"].assert_not_awaited()


def test_missing_message_is_404_without_llm(client, auth_as, chat, llm):
    auth_as(FAKE_USER)
    r = client.post(EDIT, json=_body(message_id="nao-existe"))
    assert r.status_code == 404
    assert r.json()["code"] == "message_not_found"
    llm.assert_not_awaited()


def test_cannot_target_assistant_message(client, auth_as, chat, llm):
    auth_as(FAKE_USER)
    r = client.post(EDIT, json=_body(message_id="m4"))
    assert r.status_code == 404
    llm.assert_not_awaited()


def test_message_deleted_meanwhile_is_404(client, auth_as, chat, llm):
    auth_as(FAKE_USER)
    chat["replace_chat_tail"].return_value = "not_found"
    r = client.post(EDIT, json=_body(message_id="m3"))
    assert r.status_code == 404


def test_retry_of_applied_edit_returns_saved_answer(client, auth_as, chat, llm):
    auth_as(FAKE_USER)
    chat["get_exchange_by_client_id"].return_value = {"chat_id": "chat-1", "response": "já salva"}
    r = client.post(EDIT, json=_body(message_id="m3"))
    assert r.status_code == 200
    assert r.json()["response"] == "já salva"
    llm.assert_not_awaited()
    chat["replace_chat_tail"].assert_not_awaited()


def test_db_error_is_503(client, auth_as, chat, llm):
    auth_as(FAKE_USER)
    chat["replace_chat_tail"].return_value = "error"
    r = client.post(EDIT, json=_body(message_id="m3"))
    assert r.status_code == 503
    assert r.json()["code"] == "db_unavailable"


def test_requires_login_and_a_target(client, auth_as, chat):
    # sem auth_as: o token é checado de verdade (e não tem token)
    assert client.post(EDIT, json=_body(message_id="m3")).status_code == 401
    auth_as(FAKE_USER)
    assert client.post(EDIT, json=_body()).status_code == 422


def test_concurrent_retry_returns_the_applied_edit(client, auth_as, chat, llm):
    # a outra requisição (mesmo client_id) apagou a pergunta antes desta gravar
    auth_as(FAKE_USER)
    chat["replace_chat_tail"].return_value = "not_found"
    chat["get_exchange_by_client_id"].side_effect = [None, {"chat_id": "chat-1", "response": "a que valeu"}]
    r = client.post(EDIT, json=_body(message_id="m3"))
    assert r.status_code == 200
    assert r.json()["response"] == "a que valeu"
