"""Busca que entende a conversa, linha de fonte e classificação das lacunas."""
from __future__ import annotations

import asyncio
import json

import pytest

from backend import telemetry
from backend.admin import metrics
from backend.chat import pipeline
from backend.config import settings
from backend.rag.retrieval import Snippet

VINCENT = Snippet(text="Vincent vai à escola...", title="Vincent",
                  url="https://pt.stardewvalleywiki.com/Vincent", source="wiki", score=0.45)
CAROLINE = Snippet(text="Caroline...", title="Caroline",
                   url="https://pt.stardewvalleywiki.com/Caroline", source="wiki", score=0.28)


class ScriptedLLM:
    """1ª chamada = entender a mensagem; as outras = resposta. Guarda os prompts."""

    name = "fake"
    model = "fake"

    def __init__(self, understanding: str | Exception, answer: str = "Resposta do bot."):
        self.understanding = understanding
        self.answer = answer
        self.calls: list[dict] = []

    async def complete(self, **kw):
        self.calls.append(kw)
        if kw["system"] == pipeline._UNDERSTAND_SYSTEM:
            if isinstance(self.understanding, Exception):
                raise self.understanding
            return self.understanding
        return self.answer


@pytest.fixture
def setup(monkeypatch):
    monkeypatch.setattr(settings, "RAG_GAP_SCORE", 0.35)
    searched: list[str] = []

    def _apply(understanding, snippets=(), answer="Resposta do bot."):
        llm = ScriptedLLM(understanding, answer)

        async def _retrieve(q):
            searched.append(q)
            return list(snippets)

        monkeypatch.setattr(pipeline, "get_llm", lambda: llm)
        monkeypatch.setattr(pipeline, "retrieve", _retrieve)
        return llm, searched

    return _apply


HIST = [
    {"role": "user", "content": "quem é o Vincent?"},
    {"role": "assistant", "content": "O Vincent é um menino de Pelican Town."},
]


def _run(msg, history=None):
    ev = telemetry.begin()
    answer = asyncio.run(pipeline.generate_response(msg, history=history))
    return answer, ev


def _und(tipo, busca=""):
    return json.dumps({"tipo": tipo, "busca": busca}, ensure_ascii=False)


# --------------------------------------------------------------------------- #
# Entender a mensagem
# --------------------------------------------------------------------------- #
def test_continuation_is_searched_rewritten(setup):
    llm, searched = setup(_und("jogo", "rotina do Vincent"), [VINCENT])
    _, ev = _run("qual é a rotina dele?", HIST)
    assert searched == ["rotina do Vincent"]
    assert "Vincent" in llm.calls[0]["user"]  # o histórico foi junto pra reescrita
    assert ev["question_kind"] == "jogo" and ev["search_query"] == "rotina do Vincent"


def test_understanding_failure_falls_back_to_original(setup):
    _, searched = setup(RuntimeError("groq fora"), [VINCENT])
    answer, ev = _run("qual é a rotina do Vincent?", HIST)
    # A original primeiro; com histórico, a busca de reserva com a última resposta.
    assert searched[0] == "qual é a rotina do Vincent?"
    assert len(searched) == 2 and searched[1].startswith("qual é a rotina do Vincent? ")
    assert ev["question_kind"] is None  # não classificada
    assert answer.startswith("Resposta do bot.")


@pytest.mark.parametrize("raw", ["não sei", '{"tipo": "outra"}', "{json quebrado"])
def test_garbage_understanding_falls_back(setup, raw):
    _, searched = setup(raw, [VINCENT])
    _, ev = _run("rotina do Vincent")
    assert searched == ["rotina do Vincent"] and ev["question_kind"] is None


def test_understanding_tolerates_text_around_json(setup):
    _, searched = setup('Claro! {"tipo": "jogo", "busca": "presentes da Abigail"} ok', [VINCENT])
    _run("e da Abigail?", HIST)
    assert searched == ["presentes da Abigail"]


@pytest.mark.parametrize("tipo", ["conversa", "fora"])
def test_conversa_and_fora_skip_search_and_sources(setup, tipo):
    llm, searched = setup(_und(tipo), [VINCENT])
    answer, ev = _run("de onde você tira essas informações?")
    assert searched == []
    assert "Fonte" not in answer
    assert ev["question_kind"] == tipo
    prompt = llm.calls[-1]["user"]
    assert ("regra 8" in prompt) if tipo == "conversa" else ("regra 6" in prompt)


def test_understanding_skips_gemini_fallback(monkeypatch):
    class Wrapper:
        primary = object()

    w = Wrapper()
    monkeypatch.setattr(pipeline, "get_llm", lambda: w)
    monkeypatch.setattr(settings, "LLM_FALLBACK_PROVIDER", "gemini")
    assert pipeline._understanding_llm() is Wrapper.primary  # não gasta a cota do Gemini


def test_understanding_uses_cheap_fallback(monkeypatch):
    class Wrapper:
        primary = object()

    w = Wrapper()
    monkeypatch.setattr(pipeline, "get_llm", lambda: w)
    monkeypatch.setattr(settings, "LLM_FALLBACK_PROVIDER", "anthropic")
    assert pipeline._understanding_llm() is w  # Groq sem cota: o Claude entende


def test_slow_understanding_does_not_block(setup, monkeypatch):
    monkeypatch.setattr(settings, "UNDERSTAND_TIMEOUT_SECONDS", 0.05)
    llm, searched = setup(_und("jogo", "x"), [VINCENT])
    original = llm.complete

    async def slow(**kw):
        if kw["system"] == pipeline._UNDERSTAND_SYSTEM:
            await asyncio.sleep(1)
        return await original(**kw)

    llm.complete = slow
    _run("rotina do Vincent")
    assert searched == ["rotina do Vincent"]


# --------------------------------------------------------------------------- #
# Fontes
# --------------------------------------------------------------------------- #
def test_source_line_with_link_on_objective_answer(setup):
    setup(_und("jogo", "rotina do Vincent"), [VINCENT, CAROLINE])
    answer, _ = _run("rotina do Vincent")
    assert answer.endswith("*Fonte:* [Vincent](https://pt.stardewvalleywiki.com/Vincent)")
    assert "Caroline" not in answer  # página irrelevante não é citada


def test_sources_dedup_and_limit():
    snips = [
        Snippet("a", "Vincent", "https://w/V", "wiki", 0.5),
        Snippet("b", "Vincent", "https://w/V", "wiki", 0.48),
        Snippet("c", "Escola", "https://w/E", "wiki", 0.40),
        Snippet("d", "Jodi", "https://w/J", "wiki", 0.39),
        Snippet("e", "Sam", "https://w/S", "wiki", 0.38),
    ]
    line = pipeline.format_sources(snips)
    assert line == "*Fontes:* [Vincent](https://w/V) · [Escola](https://w/E) · [Jodi](https://w/J)"


def test_source_without_https_url_is_plain_text():
    line = pipeline.format_sources([Snippet("a", "Vin]cent", "javascript:alert(1)", "wiki", 0.5)])
    assert line == "*Fonte:* Vin cent"


def test_no_relevant_page_means_no_source_and_honest_notice(setup):
    llm, _ = setup(_und("jogo", "como chegar ao andar 100 num dia"), [CAROLINE])
    answer, ev = _run("preciso chegar ao 100º andar em um único dia")
    assert "Fonte" not in answer
    assert "não encontrou isso na base" in llm.calls[-1]["user"]


# --------------------------------------------------------------------------- #
# Prompt
# --------------------------------------------------------------------------- #
def test_prompt_has_sources_rule_and_no_forum():
    p = pipeline.ASSISTANT_PERSONA
    assert "8) De onde vem o que você sabe" in p
    assert "regras 1–9" in p
    assert "fórum" not in p.replace("fóruns como fonte", "")


def test_task_prompt_references_all_rules(setup):
    llm, _ = setup(_und("jogo", "rotina do Vincent"), [VINCENT])
    _run("rotina do Vincent")
    prompt = llm.calls[-1]["user"]
    assert "regras 1–9" in prompt and "wiki/fórum" not in prompt


# --------------------------------------------------------------------------- #
# Telemetria e painel
# --------------------------------------------------------------------------- #
def _row(ev, q="pergunta"):
    return telemetry.build_chat_row(ev, question=q, is_guest=True, user_id=None, latency_ms=1)


def test_conversa_and_fora_are_not_gaps_but_keep_text(monkeypatch):
    monkeypatch.setattr(settings, "RAG_GAP_SCORE", 0.35)
    for kind in ("conversa", "fora"):
        row = _row({"question_kind": kind, "search_query": "x"})
        assert row["low_context"] is False
        assert row["question"] == "pergunta" and row["question_kind"] == kind


def test_real_gap_keeps_search_query(monkeypatch):
    monkeypatch.setattr(settings, "RAG_GAP_SCORE", 0.35)
    row = _row({"question_kind": "jogo", "search_query": "rotina do Vincent", "rag_top_score": 0.2})
    assert row["low_context"] is True and row["search_query"] == "rotina do Vincent"


def test_good_match_stores_nothing(monkeypatch):
    monkeypatch.setattr(settings, "RAG_GAP_SCORE", 0.35)
    row = _row({"question_kind": "jogo", "search_query": "rotina do Vincent", "rag_top_score": 0.45})
    assert row["question"] is None and row["search_query"] is None


EVENTS = [
    {"event": "chat", "low_context": True, "question": "lacuna nova", "question_kind": "jogo", "created_at": "3"},
    {"event": "chat", "low_context": True, "question": "lacuna antiga", "question_kind": None, "created_at": "2"},
    {"event": "chat", "low_context": False, "question": "pokemon?", "question_kind": "fora", "created_at": "4"},
    {"event": "chat", "low_context": False, "question": "quem é você", "question_kind": "conversa", "created_at": "5"},
    {"event": "chat", "low_context": False, "question": None, "question_kind": "jogo", "created_at": "6"},
]


def test_gaps_panel_filters():
    gaps = metrics.knowledge_gaps(EVENTS, 50)
    assert [g["question"] for g in gaps] == ["lacuna nova", "lacuna antiga"]
    assert [g["classified"] for g in gaps] == [True, False]
    assert [g["question"] for g in metrics.knowledge_gaps(EVENTS, 50, "fora")] == ["pokemon?"]
    assert len(metrics.knowledge_gaps(EVENTS, 50, "all")) == 4


def test_gaps_endpoint_kind_param(client, auth_as, mock_supabase):
    from tests.conftest import FAKE_ADMIN

    auth_as(FAKE_ADMIN)
    mock_supabase["fetch_rows"].return_value = EVENTS
    r = client.get("/api/v1/admin/metrics/gaps?kind=conversa")
    assert r.status_code == 200
    assert [g["question"] for g in r.json()] == ["quem é você"]
    assert client.get("/api/v1/admin/metrics/gaps?kind=xyz").status_code == 422
