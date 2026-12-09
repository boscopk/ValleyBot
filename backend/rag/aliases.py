"""Apelidos de jogador → nome na wiki PT (aliases.json).

A busca é por significado, mas "short do prefeito" não chega perto de
"Calções Roxos da Sorte" (o nome na wiki). Quando um apelido aparece, entra
uma busca a mais com o nome da wiki — mantendo o resto da busca ("short do
prefeito costurar" → "Calções Roxos da Sorte costurar").

Duas fontes: aliases.json (manual — gírias, termos genéricos, correções; tem
prioridade) e glossario_en.json (nome em inglês → título PT, gerado por
build_glossary.py a partir dos títulos da base).
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

_FILE = Path(__file__).with_name("aliases.json")
_GLOSSARY = Path(__file__).with_name("glossario_en.json")
MAX_EXTRA = 2
# Chaves do glossário que também são palavras/gírias comuns em português
# ("tire", "clara", "deu bug") ou que a IA errou na geração.
_GLOSSARY_SKIP = {"clara", "tire", "sole", "bug", "ashmoor forest"}


@lru_cache(maxsize=1)
def _aliases() -> list[tuple[re.Pattern[str], str]]:
    data = json.loads(_FILE.read_text(encoding="utf-8"))
    out = []
    for entry in data.get("apelidos", []):
        for term in entry["termos"]:
            out.append((re.compile(rf"\b{term}\b", re.IGNORECASE), entry["wiki"]))
    return out


@lru_cache(maxsize=1)
def _glossary() -> tuple[re.Pattern[str] | None, dict[str, str]]:
    """Um regex só com todos os nomes (o mais longo primeiro: "dinosaur
    mayonnaise" ganha de "mayonnaise" e não gasta duas buscas)."""
    if not _GLOSSARY.exists():
        return None, {}
    data = json.loads(_GLOSSARY.read_text(encoding="utf-8"))
    names = {k.lower(): v for k, v in data.items() if k.lower() not in _GLOSSARY_SKIP}
    if not names:
        return None, {}
    alt = "|".join(re.escape(k) for k in sorted(names, key=len, reverse=True))
    return re.compile(rf"(?<!\w)(?:{alt})(?!\w)", re.IGNORECASE), names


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

    pattern, names = _glossary()
    if pattern is not None:
        hit_any = False
        for q in queries:
            for m in pattern.finditer(q):
                wiki = names[m.group(0).lower()]
                if wiki.lower() not in q.lower():
                    add(q[:m.start()] + wiki + q[m.end():])
                hit_any = True
        if not hit_any:
            for m in pattern.finditer(message):
                add(names[m.group(0).lower()])
    return extra
