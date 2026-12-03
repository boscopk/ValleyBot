"""Funções de banco da importação (cliente do Supabase mockado)."""
import asyncio
from unittest.mock import MagicMock

from backend.db import supabase as db


class _UniqueViolation(Exception):
    code = "23505"


def _client(insert_side_effect=None, insert_data=None, select_data=None):
    client = MagicMock()
    table = client.table.return_value
    if insert_side_effect:
        table.insert.return_value.execute.side_effect = insert_side_effect
    else:
        table.insert.return_value.execute.return_value = MagicMock(data=insert_data)
    sel = table.select.return_value.eq.return_value.eq.return_value.limit.return_value
    sel.execute.return_value = MagicMock(data=select_data)
    return client


def test_create_imported_chat_unique_violation_returns_existing(monkeypatch):
    client = _client(insert_side_effect=_UniqueViolation("dup"), select_data=[{"id": "c-1"}])
    monkeypatch.setattr(db, "get_supabase", lambda: client)
    outcome, chat = asyncio.run(db.create_imported_chat("u", "imp", "t", "m"))
    assert outcome == "exists" and chat == {"id": "c-1"}


def test_create_imported_chat_other_error(monkeypatch):
    client = _client(insert_side_effect=RuntimeError("down"))
    monkeypatch.setattr(db, "get_supabase", lambda: client)
    assert asyncio.run(db.create_imported_chat("u", "imp", "t", "m")) == ("error", None)


def test_create_messages_bulk_single_insert_with_increasing_timestamps(monkeypatch):
    turns = [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"},
             {"role": "user", "content": "c"}]
    client = _client(insert_data=[{}, {}, {}])
    monkeypatch.setattr(db, "get_supabase", lambda: client)
    assert asyncio.run(db.create_messages_bulk("c-1", "u", turns)) is True

    table = client.table.return_value
    table.insert.assert_called_once()
    rows = table.insert.call_args.args[0]
    assert [r["content"] for r in rows] == ["a", "b", "c"]
    stamps = [r["timestamp"] for r in rows]
    assert stamps == sorted(stamps) and len(set(stamps)) == 3


def test_create_messages_bulk_partial_is_failure(monkeypatch):
    client = _client(insert_data=[{}])
    monkeypatch.setattr(db, "get_supabase", lambda: client)
    turns = [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}]
    assert asyncio.run(db.create_messages_bulk("c-1", "u", turns)) is False


def test_insert_messages_duplicate_client_id(monkeypatch):
    client = _client(insert_side_effect=_UniqueViolation("dup"))
    monkeypatch.setattr(db, "get_supabase", lambda: client)
    turns = [{"role": "user", "content": "a", "client_id": "c1"}, {"role": "assistant", "content": "b"}]
    assert asyncio.run(db.insert_messages("chat", "u", turns)) == "duplicate"


def test_insert_messages_puts_client_id_only_on_user_row(monkeypatch):
    client = _client(insert_data=[{}, {}])
    monkeypatch.setattr(db, "get_supabase", lambda: client)
    turns = [{"role": "user", "content": "a", "client_id": "c1"}, {"role": "assistant", "content": "b"}]
    assert asyncio.run(db.insert_messages("chat", "u", turns)) == "ok"
    rows = client.table.return_value.insert.call_args.args[0]
    assert rows[0]["client_id"] == "c1" and "client_id" not in rows[1]
