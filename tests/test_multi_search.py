"""Busca em partes (perguntas amplas), resposta sem fonte que não inventa e
raciocínio "medium" só nas perguntas amplas."""
from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import pytest

from backend import telemetry
from backend.chat import pipeline
from backend.config import settings
from backend.llm import _TimeoutLLM
from backend.llm.base import LLMProvider
from backend.rag.retrieval import Snippet


def _snip(title: str, score: float, text: str | None = None) -> Snippet:
    return Snippet(
        text=text or f"Texto sobre {title}.",
        title=title,
        url=f"https://pt.stardewvalleywiki.com/{title}",
        source="wiki",
        score=score,
    )


def _und(tipo, busca="", extras=None):
    data = {"tipo": tipo, "busca": busca}
    if extras is not None:
        data["extras"] = extras
    return json.dumps(data, ensure_ascii=False)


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
    monkeypatch.setattr(settings, "RAG_GAP_SCORE", 0.35)

    def _apply(understanding, by_query: dict[str, list[Snippet]] | None = None):
        llm = ScriptedLLM(understanding)
        searched: list[str] = []

        async def _retrieve(q):
            searched.append(q)
            return list((by_query or {}).get(q, []))

        monkeypatch.setattr(pipeline, "get_llm", lambda: llm)
        monkeypatch.setattr(pipeline, "retrieve", _retrieve)
        return llm, searched

    return _apply


def _run(msg):
    ev = telemetry.begin()
    return asyncio.run(pipeline.generate_response(msg)), ev


# --------------------------------------------------------------------------- #
# Entender: buscas extras
# --------------------------------------------------------------------------- #
def test_parse_extras_capped_and_deduped():
    und = pipeline._parse_understanding(
        _und("jogo", "vinho", ["geleia", "Vinho", "barril", "jarra", "estufa"]), "x"
    )
    assert und.extras == ["geleia", "Vinho", "barril"]  # no máximo 3
    assert und.queries == ["vinho", "geleia", "barril"]  # "Vinho" repetido sai


@pytest.mark.parametrize("extras", [None, "barril", [None, "  "]])
def test_parse_extras_tolerates_garbage(extras):
    und = pipeline._parse_understanding(_und("jogo", "vinho", extras), "x")
    assert und.queries == ["vinho"]


def test_extras_ignored_outside_game_questions():
    und = pipeline._parse_understanding(_und("conversa", "", ["barril"]), "x")
    assert und.extras == []


# --------------------------------------------------------------------------- #
# Busca em partes
# --------------------------------------------------------------------------- #
def test_broad_question_searches_each_part_and_cites_them(setup):
    llm, searched = setup(
        _und("jogo", "vinho", ["geleia", "barril"]),
        {
            "vinho": [_snip("Vinho", 0.49), _snip("Vinagre", 0.30)],
            "geleia": [_snip("Jarra de Conserva", 0.46)],
            "barril": [_snip("Barril", 0.45)],
        },
    )
    answer, ev = _run("vale mais a pena vinho ou geleia?")
    assert sorted(searched) == ["barril", "geleia", "vinho"]
    assert ev["search_query"] == "vinho | geleia | barril"
    for page in ("Vinho", "Jarra de Conserva", "Barril"):
        assert f"[{page}]" in answer  # todo subtema relevante vira fonte
        assert f"[{page}]" in llm.calls[-1]["user"]  # e aparece no material, com título


def test_broad_question_uses_medium_reasoning(setup):
    llm, _ = setup(_und("jogo", "vinho", ["geleia"]), {"vinho": [_snip("Vinho", 0.5)]})
    _run("vinho ou geleia?")
    final = llm.calls[-1]
    assert final["reasoning"] == "medium" and final["temperature"] == 0.3
    assert final["max_tokens"] == 900
    assert "estratégia prática" in final["user"]


def test_direct_question_keeps_single_search_with_medium_reasoning(setup):
    llm, searched = setup(
        _und("jogo", "presentes favoritos de Abigail", []),
        {"presentes favoritos de Abigail": [_snip("Abigail", 0.43)]},
    )
    _run("quais os presentes favoritos da Abigail?")
    assert searched == ["presentes favoritos de Abigail"]
    final = llm.calls[-1]
    assert final["reasoning"] == "medium" and final["temperature"] == 0.3
    assert final["max_tokens"] == 600  # pergunta direta: teto menor que a ampla


@pytest.mark.parametrize("tipo", ["conversa", "fora"])
def test_non_game_answers_stay_low(setup, tipo):
    llm, _ = setup(_und(tipo))
    _run("quem é você?")
    assert llm.calls[-1]["reasoning"] is None


def test_no_source_answer_stays_low(setup):
    llm, _ = setup(_und("jogo", "speedrun"), {"speedrun": [_snip("Caroline", 0.2)]})
    _run("qual a melhor rota de speedrun?")
    assert llm.calls[-1]["reasoning"] is None


def test_merge_keeps_best_of_each_search():
    a = [_snip("A1", 0.9), _snip("A2", 0.8), _snip("A3", 0.7), _snip("A4", 0.6)]
    b = [_snip("B1", 0.4)]
    merged = pipeline._merge_results([a, b], per_query=3)
    titles = [s.title for s in merged]
    assert "B1" in titles  # subtema mais fraco não some
    assert "A4" not in titles  # só os 3 melhores de cada busca


def test_merge_single_search_keeps_everything():
    a = [_snip(f"A{i}", 0.9 - i / 10) for i in range(5)]
    assert len(pipeline._merge_results([a])) == 5


def test_merge_dedupes_same_chunk():
    s = _snip("Barril", 0.5)
    assert len(pipeline._merge_results([[s], [s]])) == 1


def test_multi_context_has_titles_and_word_budget():
    snips = [_snip(f"P{i}", 0.5, text="palavra " * 300) for i in range(8)]
    ctx = pipeline._format_context(snips, multi=True)
    assert ctx.startswith("[P0]\n")
    assert "\n\n---\n\n" in ctx  # blocos continuam separados
    assert len(ctx.split()) <= 1400 + 8 * 2  # orçamento + títulos/separadores


# --------------------------------------------------------------------------- #
# Sem fonte: não inventar
# --------------------------------------------------------------------------- #
def test_no_source_answer_forbids_names_and_numbers(setup):
    llm, _ = setup(_und("jogo", "speedrun"), {"speedrun": [_snip("Caroline", 0.2)]})
    answer, _ = _run("qual a melhor rota de speedrun?")
    prompt = llm.calls[-1]["user"]
    assert "NÃO cite nomes" in prompt
    assert "outros mods não" in prompt  # pergunta de mod: avisa a cobertura
    assert "follow-up" not in prompt.split("Tarefa:")[1].replace("sem pergunta extra de follow-up", "")
    assert "Fonte" not in answer


def test_tips_are_optional_and_grounded():
    """Dicas inventadas: lista opcional, no máx. 3, cada uma com fato do material."""
    persona = pipeline.ASSISTANT_PERSONA
    assert "até 5 dicas" not in persona
    assert "OPCIONAL" in persona and "máx. 3" in persona
    assert "lista inventada" in persona
    assert "Discord" in persona  # exemplo de dica de fora do jogo, proibida


# --------------------------------------------------------------------------- #
# Provedores: raciocínio, prazo e limite da Groq
# --------------------------------------------------------------------------- #
class _Slow(LLMProvider):
    name = "slow"

    async def complete(self, **kw):
        await asyncio.sleep(0.2)
        return "ok"


@pytest.mark.asyncio
async def test_medium_reasoning_gets_longer_timeout(monkeypatch):
    monkeypatch.setattr(settings, "LLM_TIMEOUT_SECONDS", 0.05)
    monkeypatch.setattr(settings, "LLM_REASONING_TIMEOUT_SECONDS", 1)
    llm = _TimeoutLLM(_Slow())
    assert await llm.complete(system="s", user="u", reasoning="medium") == "ok"
    with pytest.raises(Exception):
        await llm.complete(system="s", user="u")


class _RateLimited(Exception):
    def __init__(self, retry_after: str):
        super().__init__("429")
        self.status_code = 429
        self.response = SimpleNamespace(headers={"retry-after": retry_after})


def _groq(monkeypatch, behaviour):
    from backend.llm import groq_provider as gp

    p = gp.GroqProvider.__new__(gp.GroqProvider)
    p.model = "openai/gpt-oss-120b"
    p._is_reasoning_model = True
    efforts: list[str] = []

    async def _create(system, user, max_tokens, temperature, effort):
        efforts.append(effort)
        return behaviour(effort)

    p._create = _create
    real_sleep = asyncio.sleep
    monkeypatch.setattr(gp.asyncio, "sleep", lambda s: real_sleep(0))
    return p, efforts


@pytest.mark.asyncio
async def test_groq_medium_rate_limit_retries_with_low(monkeypatch):
    def behaviour(effort):
        if effort == "medium":
            raise _RateLimited("3")
        return "resposta low"

    p, efforts = _groq(monkeypatch, behaviour)
    assert await p.complete(system="s", user="u", reasoning="medium") == "resposta low"
    assert efforts == ["medium", "low"]


@pytest.mark.asyncio
async def test_groq_long_wait_goes_to_fallback(monkeypatch):
    def behaviour(effort):
        raise _RateLimited("60")

    p, efforts = _groq(monkeypatch, behaviour)
    with pytest.raises(_RateLimited):
        await p.complete(system="s", user="u", reasoning="medium")
    assert efforts == ["medium"]  # esperar 60s não compensa: deixa o fallback agir


@pytest.mark.asyncio
async def test_groq_low_rate_limit_is_not_retried(monkeypatch):
    def behaviour(effort):
        raise _RateLimited("1")

    p, efforts = _groq(monkeypatch, behaviour)
    with pytest.raises(_RateLimited):
        await p.complete(system="s", user="u")
    assert efforts == ["low"]


def test_strip_model_sources_removes_model_written_source_lines():
    raw = (
        "A Abigail ama a Espada Antiga.\n\nQuer saber mais?\n\n"
        "Fonte: Stardew Valley Wiki (pt-br)\n*Fontes:* algo"
    )
    assert pipeline.strip_model_sources(raw) == "A Abigail ama a Espada Antiga.\n\nQuer saber mais?"


def test_strip_model_sources_keeps_normal_text():
    raw = "A fonte de renda principal no começo são as plantações."
    assert pipeline.strip_model_sources(raw) == raw


# --------------------------------------------------------------------------- #
# Calculadora de lucro no chat
# --------------------------------------------------------------------------- #
def _und_calc(lucro):
    return json.dumps({"tipo": "jogo", "busca": "plantações de verão", "lucro": lucro})


def test_calc_block_comes_before_answer(setup):
    llm, _ = setup(_und_calc({"estacao": "verao"}), {"plantações de verão": [_snip("Verão", 0.8)]})
    answer, ev = _run("o que plantar no verão pra lucrar?")
    assert answer.startswith("### 🧮 Calculadora de lucro")
    assert answer.index("Calculadora") < answer.index("Resposta do bot.")
    prompt = llm.calls[-1]["user"]
    assert "[Resultado da calculadora" in prompt and "NÃO repita a" in prompt
    assert ev.get("calc") is True


def test_calc_without_season_asks_and_no_table(setup):
    llm, _ = setup(_und_calc({}), {"plantações de verão": [_snip("Verão", 0.8)]})
    answer, _ = _run("qual plantação dá mais lucro?")
    assert "Calculadora de lucro" not in answer
    assert "para qual estação" in llm.calls[-1]["user"]


def test_no_calc_for_other_questions(setup):
    llm, _ = setup(_und("jogo", "Abigail"), {"Abigail": [_snip("Abigail", 0.8)]})
    answer, _ = _run("presentes da Abigail")
    assert "Calculadora" not in answer
    assert "[Resultado da calculadora" not in llm.calls[-1]["user"]


def _history_with_calc(lucro):
    req = pipeline.parse_calc_request(lucro)
    block = pipeline.format_calc_block(req.params, req.given)
    return [
        {"role": "user", "content": "o que plantar no verão pra ganhar mais?"},
        {"role": "assistant", "content": block + "\n\nComentário."},
    ]


def _run_with_history(msg, history):
    telemetry.begin()
    return asyncio.run(pipeline.generate_response(msg, history=history))


def test_calc_same_premises_not_repeated(setup):
    llm, _ = setup(_und_calc({"estacao": "verao"}), {"plantações de verão": [_snip("Verão", 0.8)]})
    hist = _history_with_calc({"estacao": "verao"})
    answer = _run_with_history("quantas plantas preciso pra ter lucro bom?", hist)
    assert "Calculadora de lucro" not in answer
    prompt = llm.calls[-1]["user"]
    assert "JÁ VIU" in prompt and "100 plantas" in prompt


def test_calc_new_premises_shows_table_again(setup):
    llm, _ = setup(
        _und_calc({"estacao": "verao", "dias": 10}), {"plantações de verão": [_snip("Verão", 0.8)]}
    )
    hist = _history_with_calc({"estacao": "verao"})
    answer = _run_with_history("e se faltarem 10 dias?", hist)
    assert answer.startswith("### 🧮 Calculadora de lucro")
    assert "JÁ VIU" not in llm.calls[-1]["user"]


def test_calc_same_premises_even_if_defaults_spelled_out(setup):
    # O fallback às vezes manda todos os campos (28 dias, nível 0...): é a mesma conta.
    full = {"estacao": "verao", "dias": 28, "nivel": 0, "fertilizante": "nenhum", "profissoes": []}
    llm, _ = setup(_und_calc(full), {"plantações de verão": [_snip("Verão", 0.8)]})
    hist = _history_with_calc({"estacao": "verao"})
    answer = _run_with_history("quantas plantas preciso?", hist)
    assert "Calculadora de lucro" not in answer
    assert "JÁ VIU" in llm.calls[-1]["user"]


def test_calc_empty_result_guide_forbids_numbers(setup):
    llm, _ = setup(_und_calc({"estacao": "verao", "dias": 2}), {"plantações de verão": [_snip("Verão", 0.8)]})
    answer, _ = _run("faltam 2 dias no verão, o que planto pra lucrar?")
    assert answer.startswith("### 🧮 Calculadora de lucro")
    prompt = llm.calls[-1]["user"]
    assert "NENHUMA plantação" in prompt and "Quem lidera" not in prompt


@pytest.mark.parametrize("und", [_und("jogo", "e na primavera?"), "não é json"])
def test_calc_season_switch_safety_net(setup, und):
    # Entendimento sem "lucro" (ou quebrado) logo depois da calculadora: a
    # troca de estação ainda vira a tabela nova.
    llm, _ = setup(und, {})
    hist = _history_with_calc({"estacao": "inverno"})
    answer = _run_with_history("e na primavera?", hist)
    assert answer.startswith("### 🧮 Calculadora de lucro")
    assert "Considerei: Primavera" in answer


def test_calc_season_switch_needs_calc_right_before(setup):
    llm, _ = setup(_und("jogo", "primavera"), {"primavera": [_snip("Primavera", 0.8)]})
    hist = [{"role": "user", "content": "oi"}, {"role": "assistant", "content": "Olá!"}]
    answer = _run_with_history("e na primavera?", hist)
    assert "Calculadora de lucro" not in answer


# --------------------------------------------------------------------------- #
# Apelidos e "não encontrei"
# --------------------------------------------------------------------------- #
def test_alias_query_is_searched_without_becoming_broad(setup):
    llm, searched = setup(_und("jogo", "short do prefeito costurar"), {
        "Calções Roxos da Sorte costurar": [_snip("Alfaiataria", 0.6)],
    })
    _run("tem como usar o short do prefeito pra fazer outro?")
    assert searched == ["short do prefeito costurar", "Calções Roxos da Sorte costurar"]
    # Apelido não vira pergunta ampla (sem títulos de bloco nem modo complexo).
    assert llm.calls[-1]["max_tokens"] != 900


def test_persona_forbids_asking_to_rephrase():
    assert "NUNCA peça pro usuário reformular" in pipeline.ASSISTANT_PERSONA
    assert "múltiplas vezes" in pipeline.ASSISTANT_PERSONA


def test_understanding_keeps_what_user_wants_in_followups():
    assert "a busca leva o assunto E o que o usuário quer saber" in pipeline._UNDERSTAND_SYSTEM


def test_no_material_guide_never_asks_to_rephrase(setup):
    llm, _ = setup(_und("jogo", "algo sem página"), {})
    _run("algo sem página na wiki?")
    prompt = llm.calls[-1]["user"]
    assert "NÃO cobre esta pergunta" in prompt
    assert "refazer a pergunta" not in prompt and "NÃO peça pro usuário reformular" in prompt


def test_failed_understanding_searches_with_last_answer(setup):
    llm, searched = setup("não é json", {})
    hist = [
        {"role": "user", "content": "o que faço com o short do prefeito?"},
        {"role": "assistant", "content": "Os **Calções Roxos da Sorte** podem ir pra sopa do Luau."},
    ]
    _run_with_history("tem como usar ele pra fazer outro?", hist)
    assert searched[0] == "tem como usar ele pra fazer outro?"
    assert searched[1] == (
        "tem como usar ele pra fazer outro? Os Calções Roxos da Sorte podem ir pra sopa do Luau."
    )


def test_understood_message_has_no_context_query(setup):
    llm, searched = setup(_und("jogo", "Calções Roxos da Sorte costurar"), {})
    hist = [{"role": "assistant", "content": "Os Calções Roxos da Sorte..."}]
    _run_with_history("tem como usar ele pra fazer outro?", hist)
    assert searched == ["Calções Roxos da Sorte costurar"]


# --------------------------------------------------------------------------- #
# Resposta cortada no limite de tokens
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("raw,expected", [
    ("Primeira frase. Os itens que você ganha aparecem na aba",
     "Primeira frase."),
    ("Parágrafo um.\n\nParágrafo dois sem fim", "Parágrafo um."),
    ("Termina bem?", "Termina bem?"),
    ("Lista:\n- Diamante: 150 ouros\n- Rubi", "Lista:\n- Diamante: 150 ouros\n- Rubi"),
    ("| a | b |\n|---|---|\n| 1 | 2 |", "| a | b |\n|---|---|\n| 1 | 2 |"),
    ("Sem pontuação nenhuma", "Sem pontuação nenhuma"),
    ('Ele disse "O Último Caminho." Depois veio', 'Ele disse "O Último Caminho."'),
])
def test_trim_cut_answer(raw, expected):
    assert pipeline.trim_cut_answer(raw) == expected
