"""Apelidos de jogador → nome da wiki (backend/rag/aliases)."""
from __future__ import annotations

from backend.rag.aliases import alias_queries


def test_alias_in_query_keeps_the_rest():
    assert alias_queries(["short do prefeito costurar"]) == ["Calções Roxos da Sorte costurar"]


def test_alias_only_in_message_adds_wiki_name():
    assert alias_queries(["uso do item"], "dá pra ficar com o shorts do Lewis?") == [
        "Calções Roxos da Sorte"
    ]


def test_speed_gro_variants_dont_overlap():
    assert alias_queries(["Deluxe Speed-Gro"]) == ["Solo Foliar Premium"]
    assert alias_queries(["speed-gro no arroz"]) == ["Solo Foliar no arroz"]


def test_no_alias_or_already_wiki_name():
    assert alias_queries(["presentes da Abigail"], "presentes da Abigail") == []
    assert alias_queries(["Calções Roxos da Sorte"], "short do prefeito") == []


def test_capped():
    qs = ["short do prefeito", "shorts roxos costurar", "short do lewis feira"]
    assert len(alias_queries(qs)) == 2


def test_mastery_question_in_caps():
    msg = ("COMPLETEI NÍVEL 10 EM TODAS AS SKILLS, APARECEU UMA MENSAGEM DE QUE "
           "ABRIU UM NOVO CAMINHO. QUE CAMINHO É ESSE?")
    assert alias_queries(["caminho desbloqueado nível 10"], msg) == [
        "Caverna de Maestria", "Habilidades"
    ]


def test_skills_becomes_habilidades():
    assert alias_queries(["skill de pesca"]) == ["Habilidades de pesca"]
    assert alias_queries(["maestria de cultivo"]) == ["Caverna de Maestria de cultivo"]


# --------------------------------------------------------------------------- #
# Glossário inglês → português (glossario_en.json, gerado por build_glossary)
# --------------------------------------------------------------------------- #
def test_glossary_english_names_in_query():
    assert alias_queries(["onde acho stardrop"]) == ["onde acho Fruta-estrela"]
    assert alias_queries(["crystalarium com diamante"]) == ["Cristalário com diamante"]
    assert alias_queries(["Secret Woods"]) == ["Bosque Secreto"]


def test_glossary_longest_name_wins():
    assert alias_queries(["dinosaur mayonnaise vale a pena"]) == [
        "Maionese de Dinossauro vale a pena"
    ]


def test_glossary_from_message_when_query_lost_it():
    assert alias_queries(["como chegar lá"], "how do I get to the Mastery Cave?") == [
        "Caverna de Maestria"
    ]


def test_glossary_skips_portuguese_words():
    assert alias_queries(["deu bug no jogo"]) == []
    assert alias_queries(["tire a dúvida sobre a clara do ovo"]) == []


def test_build_glossary_cleaning():
    from backend.rag.build_glossary import _parse, clean_pairs

    titles = ["Fruta-estrela", "Carambola", "Coral"]
    raw = '{"Fruta-estrela":"Stardrop","Carambola":"Starfruit","Coral":"Coral","Inventado":"X","Carambo'
    pairs = clean_pairs(_parse(raw), titles)
    # Igual nos dois idiomas sai; título que não existe sai; corte no fim não quebra.
    assert pairs == {"stardrop": "Fruta-estrela", "starfruit": "Carambola"}
