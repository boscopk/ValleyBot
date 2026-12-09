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
