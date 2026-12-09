"""Apelidos de jogador → nome na wiki PT (aliases.json).

A busca é por significado, mas "short do prefeito" não chega perto de
"Calções Roxos da Sorte" (o nome na wiki). Quando um apelido aparece, entra
uma busca a mais com o nome da wiki — mantendo o resto da busca ("short do
prefeito costurar" → "Calções Roxos da Sorte costurar").
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

_FILE = Path(__file__).with_name("aliases.json")
MAX_EXTRA = 2


@lru_cache(maxsize=1)
def _aliases() -> list[tuple[re.Pattern[str], str]]:
    data = json.loads(_FILE.read_text(encoding="utf-8"))
    out = []
    for entry in data.get("apelidos", []):
        for term in entry["termos"]:
            out.append((re.compile(rf"\b{term}\b", re.IGNORECASE), entry["wiki"]))
    return out


def alias_queries(queries: list[str], message: str = "") -> list[str]:
    """Buscas extras com o nome da wiki (no máx. MAX_EXTRA, sem repetir as que já
    existem). Apelido na busca → a busca com o nome trocado; só na mensagem
    (a busca reescrita perdeu o termo) → o nome da wiki sozinho."""
    have = {q.lower() for q in queries}
    extra: list[str] = []

    def add(q: str) -> None:
        q = re.sub(r"\s+", " ", q).strip()
        if q and q.lower() not in have and len(extra) < MAX_EXTRA:
            have.add(q.lower())
            extra.append(q)

    for pattern, wiki in _aliases():
        hit = False
        for q in queries:
            if pattern.search(q) and wiki.lower() not in q.lower():
                add(pattern.sub(wiki, q, count=1))
                hit = True
        if not hit and pattern.search(message):
            add(wiki)
    return extra
