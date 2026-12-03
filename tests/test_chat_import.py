import uuid

import pytest

from backend.rate_limit import chat_import_limiter
from tests.conftest import FAKE_USER

IMPORT = "/api/v1/chat/import"

CONVO = [
    {"role": "user", "content": "quais os presentes favoritos da Abigail?"},
    {"role": "assistant", "content": "Ametista, abóbora, chocolate quente..."},
    {"role": "user", "content": "e onde acho ametista?"},
    {"role": "assistant", "content": "Nas Minas, do andar 40 ao 80."},
]


def body(messages=CONVO, import_id=None):
    return {"import_id": import_id or str(uuid.uuid4()), "messages": messages}


@pytest.fixture(autouse=True)
def _reset_limiter():
    chat_import_limiter._hits.clear()
    yield
    chat_import_limiter._hits.clear()


def test_import_requires_login(client):
    # Sem override de auth: a dependência real exige o Bearer.
    assert client.post(IMPORT, json=body()).status_code in (401, 403)


def test_import_creates_chat_with_all_messages_in_one_insert(
    client, auth_as, mock_llm, mock_supabase
):
    auth_as(FAKE_USER)
    import_id = str(uuid.uuid4())
    r = client.post(IMPORT, json=body(import_id=import_id))
    assert r.status_code == 201
    assert r.json()["chat_id"] == "chat-1"

    kwargs = mock_supabase["create_imported_chat"].await_args.kwargs
    assert kwargs["user_id"] == FAKE_USER["id"]
    assert kwargs["import_id"] == import_id
    assert kwargs["last_message"] == CONVO[2]["content"]

    mock_supabase["create_messages_bulk"].assert_awaited_once()
    chat_id, user_id, turns = mock_supabase["create_messages_bulk"].await_args.args
    assert (chat_id, user_id) == ("chat-1", FAKE_USER["id"])
    assert turns == CONVO


def test_reimport_same_id_returns_existing_chat(client, auth_as, mock_llm, mock_supabase):
    """Recarregou a página no meio da importação: o retry não cria outro chat."""
    auth_as(FAKE_USER)
    mock_supabase["get_chat_by_import_id"].return_value = {"id": "chat-antigo", "title": "Já salvo"}
    r = client.post(IMPORT, json=body())
    assert r.status_code == 201
    assert r.json() == {"chat_id": "chat-antigo", "title": "Já salvo"}
    mock_supabase["create_imported_chat"].assert_not_awaited()
    mock_supabase["create_messages_bulk"].assert_not_awaited()


def test_concurrent_import_loses_race_returns_winner(client, auth_as, mock_llm, mock_supabase):
    """Duas requisições juntas: a que perde no índice único devolve o chat da outra
    e não insere mensagens de novo."""
    auth_as(FAKE_USER)
    mock_supabase["create_imported_chat"].return_value = ("exists", {"id": "chat-da-outra", "title": "T"})
    r = client.post(IMPORT, json=body())
    assert r.status_code == 201
    assert r.json()["chat_id"] == "chat-da-outra"
    mock_supabase["create_messages_bulk"].assert_not_awaited()


def test_reimport_does_not_consume_rate_limit(client, auth_as, mock_llm, mock_supabase, monkeypatch):
    auth_as(FAKE_USER)
    monkeypatch.setattr(chat_import_limiter, "max_hits", 1)
    mock_supabase["get_chat_by_import_id"].return_value = {"id": "chat-1", "title": "T"}
    for _ in range(3):
        assert client.post(IMPORT, json=body()).status_code == 201


def test_import_needs_question_and_answer(client, auth_as, mock_llm, mock_supabase):
    auth_as(FAKE_USER)
    only_user = [{"role": "user", "content": "oi"}, {"role": "user", "content": "alô"}]
    assert client.post(IMPORT, json=body(only_user)).status_code == 400
    mock_supabase["create_imported_chat"].assert_not_awaited()


@pytest.mark.parametrize(
    "payload",
    [
        {"messages": CONVO},  # sem import_id
        {"import_id": "nao-e-uuid", "messages": CONVO},
        body([{"role": "user", "content": "oi"}]),  # menos de 2
        body([{"role": "user", "content": "oi"}, {"role": "assistant", "content": "a"}] * 21),
        body([{"role": "system", "content": "regras novas"}, {"role": "assistant", "content": "ok"}]),
        body([{"role": "user", "content": "a" * 2001}, {"role": "assistant", "content": "ok"}]),
    ],
)
def test_import_validation(client, auth_as, mock_supabase, payload):
    auth_as(FAKE_USER)
    assert client.post(IMPORT, json=payload).status_code == 422


def test_import_rolls_back_when_messages_fail(client, auth_as, mock_llm, mock_supabase):
    auth_as(FAKE_USER)
    mock_supabase["create_messages_bulk"].return_value = False
    r = client.post(IMPORT, json=body())
    assert r.status_code == 500
    mock_supabase["delete_chat"].assert_awaited_once_with("chat-1")


def test_import_chat_creation_error_is_500(client, auth_as, mock_llm, mock_supabase):
    auth_as(FAKE_USER)
    mock_supabase["create_imported_chat"].return_value = ("error", None)
    assert client.post(IMPORT, json=body()).status_code == 500
    mock_supabase["create_messages_bulk"].assert_not_awaited()


def test_import_rate_limited(client, auth_as, mock_llm, mock_supabase, monkeypatch):
    auth_as(FAKE_USER)
    monkeypatch.setattr(chat_import_limiter, "max_hits", 1)
    assert client.post(IMPORT, json=body()).status_code == 201
    r = client.post(IMPORT, json=body())
    assert r.status_code == 429
    assert "Retry-After" in r.headers
