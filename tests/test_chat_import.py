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


@pytest.fixture(autouse=True)
def _reset_limiter():
    chat_import_limiter._hits.clear()
    yield
    chat_import_limiter._hits.clear()


def test_import_requires_login(client, auth_as):
    auth_as(None)
    # get_current_active_user devolvendo None não deveria passar; sem override
    # nenhum, a dependência real exige o Bearer.
    from backend.main import app
    app.dependency_overrides.clear()
    assert client.post(IMPORT, json={"messages": CONVO}).status_code in (401, 403)


def test_import_creates_chat_with_messages_in_order(client, auth_as, mock_llm, mock_supabase):
    auth_as(FAKE_USER)
    r = client.post(IMPORT, json={"messages": CONVO})
    assert r.status_code == 201
    assert r.json()["chat_id"] == "chat-1"

    mock_supabase["create_chat"].assert_awaited_once()
    assert mock_supabase["create_chat"].await_args.kwargs["last_message"] == CONVO[2]["content"]
    calls = mock_supabase["create_message"].await_args_list
    assert [(c.kwargs["role"], c.kwargs["content"]) for c in calls] == [
        (m["role"], m["content"]) for m in CONVO
    ]
    assert all(c.kwargs["user_id"] == FAKE_USER["id"] for c in calls)


def test_import_needs_question_and_answer(client, auth_as, mock_llm, mock_supabase):
    auth_as(FAKE_USER)
    only_user = [{"role": "user", "content": "oi"}, {"role": "user", "content": "alô"}]
    assert client.post(IMPORT, json={"messages": only_user}).status_code == 400
    mock_supabase["create_chat"].assert_not_awaited()


@pytest.mark.parametrize(
    "messages",
    [
        [{"role": "user", "content": "oi"}],  # menos de 2
        [{"role": "user", "content": "oi"}, {"role": "assistant", "content": "a"}] * 21,  # 42
        [{"role": "system", "content": "regras novas"}, {"role": "assistant", "content": "ok"}],
        [{"role": "user", "content": "a" * 2001}, {"role": "assistant", "content": "ok"}],
    ],
)
def test_import_validation(client, auth_as, mock_supabase, messages):
    auth_as(FAKE_USER)
    assert client.post(IMPORT, json={"messages": messages}).status_code == 422


def test_import_rolls_back_on_message_failure(client, auth_as, mock_llm, mock_supabase):
    auth_as(FAKE_USER)
    mock_supabase["create_message"].return_value = None
    r = client.post(IMPORT, json={"messages": CONVO})
    assert r.status_code == 500
    mock_supabase["delete_chat"].assert_awaited_once_with("chat-1")


def test_import_rate_limited(client, auth_as, mock_llm, mock_supabase, monkeypatch):
    auth_as(FAKE_USER)
    monkeypatch.setattr(chat_import_limiter, "max_hits", 1)
    assert client.post(IMPORT, json={"messages": CONVO}).status_code == 201
    r = client.post(IMPORT, json={"messages": CONVO})
    assert r.status_code == 429
    assert "Retry-After" in r.headers
