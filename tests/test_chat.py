from tests.conftest import FAKE_USER

SEND = "/api/v1/chat/send"


def test_guest_send(client, auth_as, mock_llm):
    auth_as(None)  # visitante
    r = client.post(SEND, json={"message": "como planto no outono?"})
    assert r.status_code == 200
    body = r.json()
    assert body["guest"] is True
    assert body["chat_id"] is None
    assert body["response"]


def test_empty_message_rejected(client, auth_as, mock_llm):
    auth_as(None)
    r = client.post(SEND, json={"message": "   "})
    assert r.status_code == 400


def test_missing_message_is_422(client, auth_as, mock_llm):
    auth_as(None)
    assert client.post(SEND, json={}).status_code == 422


def test_greeting_shortcuts_llm(client, auth_as, monkeypatch):
    auth_as(None)
    from unittest.mock import AsyncMock

    called = AsyncMock()
    monkeypatch.setattr("backend.chat.pipeline.get_llm", lambda: called)
    r = client.post(SEND, json={"message": "oi"})
    assert r.status_code == 200
    assert "ajudar" in r.json()["response"].lower()
    called.assert_not_called()


def test_authenticated_send_persists(client, auth_as, mock_llm, mock_supabase):
    auth_as(FAKE_USER)
    r = client.post(SEND, json={"message": "quais peixes tem no lago da montanha?"})
    assert r.status_code == 200
    body = r.json()
    assert body["guest"] is False
    assert body["chat_id"] == "chat-1"
    mock_supabase["create_chat"].assert_awaited()
    assert mock_supabase["create_message"].await_count == 2


def test_send_with_unknown_chat_id_is_403(client, auth_as, mock_llm, mock_supabase):
    auth_as(FAKE_USER)
    mock_supabase["get_user_chats"].return_value = []  # nenhum chat é do usuário
    r = client.post(SEND, json={"message": "continua aí", "chat_id": "chat-velho-inexistente"})
    assert r.status_code == 403
    mock_supabase["create_message"].assert_not_awaited()


def test_send_with_owned_chat_id_continues(client, auth_as, mock_llm, mock_supabase):
    auth_as(FAKE_USER)
    mock_supabase["get_user_chats"].return_value = [{"id": "chat-1"}]
    r = client.post(SEND, json={"message": "continua aí", "chat_id": "chat-1"})
    assert r.status_code == 200
    assert r.json()["chat_id"] == "chat-1"
    mock_supabase["create_chat"].assert_not_awaited()


def test_ingame_requires_token(client, mock_llm, monkeypatch):
    monkeypatch.setattr("backend.chat.routes.settings.MOD_API_TOKEN", "segredo")
    assert client.post("/api/v1/chat/ingame", json={"message": "oi"}).status_code == 401
    ok = client.post(
        "/api/v1/chat/ingame",
        json={"message": "oi"},
        headers={"X-Game-Token": "segredo"},
    )
    assert ok.status_code == 200
    assert ok.json()["response"]
