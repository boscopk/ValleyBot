"""Mods "Meu jogo" (SVE e Ridgeside): busca por namespace, detecção que só
sugere, rótulos no material/fontes, validação da API e ingestão por wiki."""
from __future__ import annotations

import asyncio
import json
import uuid
from unittest.mock import AsyncMock

import pytest

from backend import telemetry
from backend.chat import pipeline
from backend.config import settings
from backend.ingest import clean, mediawiki
from backend.mods import detect_mods, normalize_mods
from backend.rag.retrieval import Snippet
from tests.conftest import FAKE_USER

SEND = "/api/v1/chat/send"
EDIT = "/api/v1/chat/edit"


def _snip(title: str, score: float, source: str = "wiki") -> Snippet:
    base = {
        "wiki": "https://pt.stardewvalleywiki.com/",
        "sve": "https://stardew-valley-expanded.fandom.com/wiki/",
        "rsv": "https://ridgeside.fandom.com/wiki/",
    }[source]
    return Snippet(
        text=f"Texto sobre {title}.", title=title, url=base + title,
        source=source, score=score,
    )


def _und(busca: str, mod: str | None = None, tipo: str = "jogo", en: str = "") -> str:
    return json.dumps({"tipo": tipo, "busca": busca, "extras": [], "mod": mod, "en": en})


class ScriptedLLM:
    name = "fake"
    model = "fake"

    def __init__(self, understanding: str):
        self.understanding = understanding
        self.calls: list[dict] = []

    async def complete(self, **kw):
        self.calls.append(kw)
        if kw["system"] == pipeline._UNDERSTAND_SYSTEM:
            return self.understanding
        return "Resposta do bot."


@pytest.fixture
def setup(monkeypatch):
    """Base PT via `retrieve(q)`; mods via `retrieve_multi(q, namespaces)` —
    `by_ns` mapeia namespace (None = jogo base) -> trechos."""
    monkeypatch.setattr(settings, "RAG_GAP_SCORE", 0.35)

    def _apply(understanding, by_ns: dict | None = None):
        llm = ScriptedLLM(understanding)
        calls: list[tuple] = []
        en_queries: list = []
        _apply.en_queries = en_queries
        by_ns = by_ns or {}

        async def _retrieve(q):
            calls.append(("base", q))
            return list(by_ns.get(None, []))

        async def _retrieve_multi(q, namespaces, mod_query=None):
            calls.append(("multi", q, tuple(namespaces)))
            en_queries.append(mod_query)
            # O retrieval devolve o metadata cru; o pipeline marca o source do mod.
            return [
                [Snippet(s.text, s.title, s.url, "x", s.score) for s in by_ns.get(ns, [])]
                if ns else list(by_ns.get(None, []))
                for ns in namespaces
            ]

        monkeypatch.setattr(pipeline, "get_llm", lambda: llm)
        monkeypatch.setattr(pipeline, "retrieve", _retrieve)
        monkeypatch.setattr(pipeline, "retrieve_multi", _retrieve_multi)
        return llm, calls

    return _apply


def _run(msg, mods=None):
    ev = telemetry.begin()
    return asyncio.run(pipeline.generate_response(msg, mods=mods)), ev


# --------------------------------------------------------------------------- #
# Registro / detecção por palavra-chave
# --------------------------------------------------------------------------- #
def test_detect_mods_by_name():
    assert detect_mods("presentes da Sophia no SVE") == ["sve"]
    assert detect_mods("como chegar em Ridgeside Village?") == ["rsv"]
    assert detect_mods("stardew valley expanded e ridgeside juntos") == ["sve", "rsv"]
    assert detect_mods("presentes da Abigail") == []
    assert detect_mods("sveltekit") == []  # palavra inteira


def test_normalize_mods_filters_and_orders():
    assert normalize_mods(["rsv", "SVE", "rsv", "outro", None]) == ["sve", "rsv"]
    assert normalize_mods(None) == []


def test_parse_understanding_mod_only_for_game():
    assert pipeline._parse_understanding(_und("Sophia", "sve"), "x").mod == "sve"
    assert pipeline._parse_understanding(_und("Sophia", "outro"), "x").mod is None
    assert pipeline._parse_understanding(_und("", "sve", tipo="conversa"), "x").mod is None


# --------------------------------------------------------------------------- #
# Busca
# --------------------------------------------------------------------------- #
def test_without_mods_no_mod_search(setup):
    llm, calls = setup(_und("presentes da Abigail"), {None: [_snip("Abigail", 0.8)]})
    _, ev = _run("quais presentes a Abigail gosta?")
    assert calls == [("base", "presentes da Abigail")]
    assert ev["suggest_mods"] == [] and ev["mods"] == []
    assert "[SVE]" not in llm.calls[-1]["user"]


def test_active_mod_searches_its_namespace_and_wins(setup):
    llm, calls = setup(
        _und("presentes da Olivia"),
        {None: [_snip("Presentes", 0.40)], "sve": [_snip("Olivia", 0.42, "sve")]},
    )
    answer, ev = _run("o que dar de presente pra Olivia?", mods=["sve"])
    assert calls == [("multi", "presentes da Olivia", (None, "sve"))]
    prompt = llm.calls[-1]["user"]
    # Trecho do mod rotulado, com o empurrãozinho no score, e vem antes do base.
    assert prompt.index("[SVE] Olivia") < prompt.index("[Presentes]")
    assert ev["rag_top_title"] == "Olivia"
    assert "Stardew Valley Expanded" in prompt  # guia do mod ligado
    assert "SVE · Olivia" in answer and "stardew-valley-expanded.fandom.com" in answer
    assert ev["suggest_mods"] == []


def test_detected_mod_is_searched_and_suggested_not_enabled(setup):
    llm, calls = setup(_und("Sophia", "sve"), {"sve": [_snip("Sophia", 0.7, "sve")]})
    answer, ev = _run("quem é a Sophia?")
    assert calls == [("multi", "Sophia", (None, "sve"))]
    assert ev["suggest_mods"] == ["sve"]
    assert ev["mods"] == []  # não ligou sozinho
    prompt = llm.calls[-1]["user"]
    assert "NÃO marcou o Stardew Valley Expanded" in prompt
    assert "SVE · Sophia" in answer


def test_keyword_detection_works_even_if_understanding_fails(setup, monkeypatch):
    monkeypatch.setattr(settings, "UNDERSTAND_TIMEOUT_SECONDS", 0.01)

    class Slow(ScriptedLLM):
        async def complete(self, **kw):
            if kw["system"] == pipeline._UNDERSTAND_SYSTEM:
                await asyncio.sleep(1)
            return await super().complete(**kw)

    _, calls = setup("{}", {"rsv": [_snip("Alissa", 0.6, "rsv")]})
    slow = Slow("{}")
    monkeypatch.setattr(pipeline, "get_llm", lambda: slow)
    _, ev = _run("presentes da Alissa no ridgeside")
    assert calls[0][2] == (None, "rsv")
    assert ev["suggest_mods"] == ["rsv"]


def test_active_mod_not_suggested_again(setup):
    _, _ = setup(_und("Sophia", "sve"), {"sve": [_snip("Sophia", 0.7, "sve")]})
    _, ev = _run("quem é a Sophia?", mods=["sve"])
    assert ev["suggest_mods"] == [] and ev["mods"] == ["sve"]


def test_conversation_message_does_not_trigger_mods(setup):
    _, calls = setup(_und("", tipo="conversa"))
    _, ev = _run("você conhece o SVE?")
    assert calls == []
    assert ev["suggest_mods"] == []


def test_sources_dedupe_same_title_across_base_and_mod():
    line = pipeline.format_sources(
        [_snip("Abigail", 0.8), _snip("Abigail", 0.7, "sve")]
    )
    assert "[Abigail](https://pt.stardewvalleywiki.com/Abigail)" in line
    assert "[SVE · Abigail](https://stardew-valley-expanded.fandom.com/wiki/Abigail)" in line


def test_no_source_answer_names_the_detected_mod(setup):
    llm, _ = setup(_und("Sophia", "sve"), {})
    answer, ev = _run("quem é a Sophia?")
    prompt = llm.calls[-1]["user"]
    assert "parece ser do mod Stardew Valley Expanded" in prompt
    assert "Meu jogo" in prompt  # explica onde ligar
    assert "NÃO peça pro usuário reformular" in prompt
    assert ev["suggest_mods"] == ["sve"]


def test_english_query_goes_to_mod_namespaces(setup):
    _, calls = setup(_und("fazenda do avô", "sve", en="Grandpa's Farm"))
    _run("onde fica a fazenda do avô no Expanded?")
    assert calls == [("multi", "fazenda do avô", (None, "sve"))]
    assert setup.en_queries == ["Grandpa's Farm"]


def test_parse_understanding_english_only_for_game():
    assert pipeline._parse_understanding(_und("Sophia", en="Sophia"), "x").query_en == "Sophia"
    assert pipeline._parse_understanding(_und("", tipo="conversa", en="hi"), "x").query_en is None
    assert pipeline._parse_understanding(_und("Sophia"), "x").query_en is None


# --------------------------------------------------------------------------- #
# Telemetria
# --------------------------------------------------------------------------- #
def test_usage_row_has_mods_only_when_present():
    kw = dict(question="q", is_guest=True, user_id=None, latency_ms=1)
    assert "mods" not in telemetry.build_chat_row({"mods": []}, **kw)
    assert telemetry.build_chat_row({"mods": ["rsv"]}, **kw)["mods"] == ["rsv"]


# --------------------------------------------------------------------------- #
# API
# --------------------------------------------------------------------------- #
@pytest.fixture
def answer(monkeypatch):
    async def fake(message, history=None, mods=None):
        fake.mods = mods
        telemetry.note(suggest_mods=["rsv"] if "alissa" in message.lower() else [])
        return "resposta"

    fake.mods = None
    monkeypatch.setattr("backend.chat.routes.generate_response", fake)
    monkeypatch.setattr("backend.chat.routes.generate_chat_title", AsyncMock(return_value="Título"))
    return fake


def test_send_rejects_unknown_mod(client):
    r = client.post(SEND, json={"message": "oi", "mods": ["stardew-plus"]})
    assert r.status_code == 422


def test_guest_send_passes_mods_and_returns_suggestion(client, answer):
    r = client.post(SEND, json={"message": "presentes da Alissa?", "mods": ["sve"]})
    assert r.status_code == 200, r.text
    assert answer.mods == ["sve"]
    assert r.json()["suggest_mods"] == ["rsv"]


def test_new_chat_saves_mods(client, auth_as, mock_supabase, answer):
    auth_as(FAKE_USER)
    r = client.post(SEND, json={"message": "e a Olivia?", "mods": ["sve"]})
    assert r.status_code == 200, r.text
    assert mock_supabase["create_chat"].await_args.kwargs["mods"] == ["sve"]


def test_existing_chat_uses_saved_mods_when_omitted(client, auth_as, mock_supabase, answer):
    auth_as(FAKE_USER)
    mock_supabase["get_user_chats"].return_value = [{"id": "chat-1", "mods": ["rsv"]}]
    r = client.post(SEND, json={"message": "e a Alissa?", "chat_id": "chat-1"})
    assert r.status_code == 200, r.text
    assert answer.mods == ["rsv"]
    assert not any("mods" in c.kwargs for c in mock_supabase["update_chat"].await_args_list)


def test_existing_chat_updates_mods_when_changed(client, auth_as, mock_supabase, answer):
    auth_as(FAKE_USER)
    mock_supabase["get_user_chats"].return_value = [{"id": "chat-1", "mods": None}]
    r = client.post(SEND, json={"message": "oi de novo", "chat_id": "chat-1", "mods": ["sve", "rsv"]})
    assert r.status_code == 200, r.text
    assert answer.mods == ["sve", "rsv"]
    assert any(c.kwargs.get("mods") == ["sve", "rsv"] for c in mock_supabase["update_chat"].await_args_list)


def test_edit_uses_saved_mods(client, auth_as, mock_supabase, answer):
    auth_as(FAKE_USER)
    mock_supabase["get_user_chats"].return_value = [{"id": "chat-1", "mods": ["sve"]}]
    mock_supabase["get_chat_messages"].return_value = [
        {"id": "m1", "role": "user", "content": "quem é a Sophia?", "client_id": "c1"},
        {"id": "m2", "role": "assistant", "content": "..."},
    ]
    r = client.post(
        EDIT,
        json={"chat_id": "chat-1", "message": "quem é a Olivia?", "client_id": str(uuid.uuid4()), "message_id": "m1"},
    )
    assert r.status_code == 200, r.text
    assert answer.mods == ["sve"]


# --------------------------------------------------------------------------- #
# Ingestão
# --------------------------------------------------------------------------- #
def test_fandom_deny_list():
    w = mediawiki.SVE
    for t in ("Directory", "Templates", "Energy/doc", "Version History", "SVE rus", "Места", "File"):
        assert w.is_denied(t), t
    for t in ("Olivia", "Rusty Blade", "Blue Moon Wine", "Compatibility"):
        assert not w.is_denied(t), t
    assert w.page_url("Blue Moon Wine") == "https://stardew-valley-expanded.fandom.com/wiki/Blue_Moon_Wine"
    assert mediawiki.page_url("Abigail") == "https://pt.stardewvalleywiki.com/Abigail"


def test_clean_fandom_infobox_tables_and_navigation():
    words = " ".join(["palavra"] * 50)
    html = f"""
    <div class="mw-parser-output">
      <aside class="portable-infobox">
        <h2 class="pi-title">Olivia</h2>
        <div class="pi-data"><h3 class="pi-data-label">Birthday</h3><div class="pi-data-value">Spring 15</div></div>
        <div class="pi-data"><h3 class="pi-data-label">Best Gifts</h3><div class="pi-data-value"><a>Carp</a><br/><a>Pillowsoft Cheezy Sandwich</a></div></div>
      </aside>
      <p>Olivia lives next to Pierre. {words}</p>
      <h2><span class="mw-headline">Gifts</span></h2>
      <table class="article-table"><tr><th>Love</th><td>Wine</td></tr></table>
      <h2><span class="mw-headline">Site Navigation</span></h2>
      <table class="article-table"><tr><td>Items</td><td>Amber • Boomerang</td></tr></table>
    </div>"""
    text = clean.extract_text(html)
    assert "| Birthday | Spring 15 |" in text
    assert "| Love | Wine |" in text
    assert "| Best Gifts | Carp, Pillowsoft Cheezy Sandwich |" in text
    assert "## Gifts" in text
    assert "Site Navigation" not in text and "Boomerang" not in text


def test_patch_saves_mods_without_reordering(client, auth_as, mock_supabase):
    auth_as(FAKE_USER)
    mock_supabase["get_user_chats"].return_value = [{"id": "chat-1"}]
    r = client.patch("/api/v1/chat/history/chat-1", json={"mods": ["rsv", "sve"]})
    assert r.status_code == 200, r.text
    mock_supabase["update_chat"].assert_awaited_with(
        chat_id="chat-1", title=None, mods=["sve", "rsv"], touch=False
    )
    mock_supabase["create_user_log"].assert_not_awaited()  # não é renomear


def test_patch_needs_title_or_mods(client, auth_as, mock_supabase):
    auth_as(FAKE_USER)
    assert client.patch("/api/v1/chat/history/chat-1", json={}).status_code == 422
    assert client.patch("/api/v1/chat/history/chat-1", json={"mods": ["outro"]}).status_code == 422
