"""Fixtures compartilhadas.

Nenhum teste toca em rede: Supabase, LLM e RAG são todos mockados. O env dummy
abaixo é setado ANTES de importar `backend` para o CI (sem `.env`) não quebrar;
localmente o `.env` real preenche o que já não estiver no ambiente.
"""
from __future__ import annotations

import os
from unittest.mock import AsyncMock

os.environ.setdefault("SUPABASE_URL", "https://test.supabase.co")
os.environ.setdefault("SUPABASE_KEY", "test-anon-key")
os.environ.setdefault("SUPABASE_SERVICE_KEY", "test-service-key")
os.environ.setdefault("SUPABASE_JWT_SECRET", "test-jwt-secret")
os.environ.setdefault("PINECONE_API_KEY", "test-pinecone-key")
os.environ.setdefault("GEMINI_API_KEY", "test-gemini-key")
os.environ.setdefault("LLM_PROVIDER", "gemini")
# Eventos de uso gravam no Supabase em segundo plano; nos testes, desligados
# (tests/test_telemetry.py liga explicitamente com o insert mockado).
os.environ["USAGE_EVENTS_ENABLED"] = "false"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend.auth import security  # noqa: E402
from backend.main import app  # noqa: E402

FAKE_USER = {
    "id": "user-123",
    "email": "fazendeiro@example.com",
    "username": "fazendeiro",
    "avatar_url": None,
    "bio": None,
    "is_admin": False,
    "is_active": True,
    "created_at": "2026-01-01T00:00:00+00:00",
}
FAKE_ADMIN = {**FAKE_USER, "id": "admin-1", "username": "chefe", "is_admin": True}


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def auth_as():
    """Uso: `auth_as(FAKE_USER)` dentro do teste. Limpa os overrides no fim."""

    def _apply(user: dict | None):
        app.dependency_overrides[security.get_current_user] = lambda: user
        app.dependency_overrides[security.get_current_active_user] = lambda: user
        app.dependency_overrides[security.get_current_active_user_optional] = lambda: user
        return user

    yield _apply
    app.dependency_overrides.clear()


@pytest.fixture
def mock_llm(monkeypatch):
    """Neutraliza LLM e RAG no pipeline de chat."""

    class _FakeLLM:
        name = "fake"
        model = "fake-model"

        async def complete(self, **_kw):
            return "Resposta de teste do ValleyBot."

    monkeypatch.setattr("backend.chat.pipeline.get_llm", lambda: _FakeLLM())
    monkeypatch.setattr("backend.chat.pipeline.retrieve", AsyncMock(return_value=[]))


@pytest.fixture
def mock_supabase(monkeypatch):
    """Substitui as funções de dados por AsyncMocks. Cada teste pode sobrescrever
    um item específico via `stubs["nome"].return_value = ...`."""
    defaults = {
        "backend.chat.routes.create_chat": {"id": "chat-1"},
        "backend.chat.routes.insert_messages": "ok",
        "backend.chat.routes.get_exchange_by_client_id": None,
        "backend.chat.routes.get_chat_messages": [],
        "backend.chat.routes.get_chat_by_import_id": None,
        "backend.chat.routes.create_imported_chat": ("created", {"id": "chat-1", "title": "Presentes da Abigail"}),
        "backend.chat.routes.create_messages_bulk": True,
        "backend.chat.routes.get_user_chats": [],
        "backend.chat.routes.update_chat": {
            "id": "chat-1", "user_id": "user-123", "title": "Dicas de pesca",
            "season": "spring", "day": 1, "last_message": "oi",
            "created_at": "2026-01-01T00:00:00+00:00", "updated_at": "2026-01-01T00:00:00+00:00",
        },
        "backend.chat.routes.update_user_stats": {},
        "backend.chat.routes.create_user_log": {},
        "backend.chat.routes.delete_chat": True,
        "backend.chat.routes.delete_exchange_by_client_id": None,
        "backend.chat.routes.replace_chat_tail": "ok",
        "backend.auth.routes.update_profile": {"id": "user-123", "username": "novo"},
        "backend.auth.routes.create_user_log": {},
        "backend.auth.routes.upload_user_avatar": "https://cdn/avatar.png",
        "backend.feedback.routes.create_user_log": {},
        "backend.feedback.routes.create_user_feedback": {
            "id": "fb-1", "user_id": "user-123", "type": "bug",
            "content": "algo", "status": "pending",
        },
        "backend.admin.routes.get_all_users": [],
        "backend.admin.routes.get_all_donations": [],
        "backend.admin.routes.get_all_feedback": [],
        "backend.admin.routes.get_system_stats": {
            "total_users": 3, "total_chats": 7, "total_messages": 42,
        },
        "backend.admin.routes.update_feedback_status": {"id": "fb-1", "status": "resolved"},
        "backend.admin.routes.create_user_log": {},
        "backend.admin.routes.fetch_rows": [],
    }
    stubs: dict[str, AsyncMock] = {}
    for path, value in defaults.items():
        mock = AsyncMock(return_value=value)
        monkeypatch.setattr(path, mock)
        stubs[path.rsplit(".", 1)[-1]] = mock
    return stubs


@pytest.fixture(autouse=True)
def _reset_rate_limits():
    """Limitadores são globais do módulo (inclusive o teto geral de visitantes,
    30/min): sem limpar, a soma de testes estourava o teto e um quebrava o outro."""
    from backend import rate_limit

    def _clear():
        for v in vars(rate_limit).values():
            if isinstance(v, rate_limit.SlidingWindowLimiter):
                v._hits.clear()
                v._next_sweep = 0.0

    _clear()
    yield
    _clear()
