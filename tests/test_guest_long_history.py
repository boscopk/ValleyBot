"""Resposta longa do bot no histórico de visitante / importação.

O bot responde até ~3500 caracteres (900 tokens + linha de fontes) e o
visitante manda a conversa inteira de volta a cada pergunta. Com um teto de
2000 pra qualquer mensagem, a pergunta seguinte a uma resposta longa voltava
422 ("Não enviada") e a importação ao criar conta falhava.
"""
import uuid

import pytest

from backend.rate_limit import chat_import_limiter
from tests.conftest import FAKE_USER

SEND = "/api/v1/chat/send"
IMPORT = "/api/v1/chat/import"
LONG_ANSWER = "Para-raios: " + "x" * 3500


@pytest.fixture(autouse=True)
def _reset_limiter():
    chat_import_limiter._hits.clear()
    yield
    chat_import_limiter._hits.clear()


def _history(answer=LONG_ANSWER, question="como faço para-raios?"):
    return [{"role": "user", "content": question}, {"role": "assistant", "content": answer}]


def test_guest_can_continue_after_long_answer(client, auth_as, mock_llm):
    auth_as(None)
    r = client.post(SEND, json={"message": "mesmo com azar?", "history": _history()})
    assert r.status_code == 200, r.text


def test_long_answer_can_be_imported(client, auth_as, mock_llm, mock_supabase):
    auth_as(FAKE_USER)
    r = client.post(
        IMPORT, json={"import_id": str(uuid.uuid4()), "messages": _history()}
    )
    assert r.status_code == 201, r.text


def test_answer_over_assistant_limit_rejected(client, auth_as):
    auth_as(None)
    r = client.post(SEND, json={"message": "e aí?", "history": _history(answer="x" * 6001)})
    assert r.status_code == 422


def test_user_turn_keeps_2000_limit(client, auth_as):
    # Fala de usuário no histórico continua com o mesmo teto da pergunta.
    auth_as(None)
    r = client.post(
        SEND, json={"message": "e aí?", "history": _history(question="a" * 2001, answer="ok")}
    )
    assert r.status_code == 422
