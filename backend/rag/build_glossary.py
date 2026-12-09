"""Gera backend/rag/glossario_en.json: nome em inglês → título da wiki PT.

Quem joga em inglês (ou viu vídeo gringo) pergunta "Stardrop", "Mastery Cave";
a wiki PT chama de "Fruta Estelar", "Caverna de Maestria". A busca por
significado às vezes acha, às vezes não — com o glossário, entra uma busca a
mais com o título PT (ver aliases.py).

Como: lista os títulos das páginas do jogo base que já estão no Pinecone
(1º trecho de cada página) e pede à IA o nome oficial em inglês de cada um —
esse sentido é o fácil (os nomes em inglês são os conhecidos). O lado PT é
sempre um título real; um nome em inglês errado só gera uma busca inútil.

Uso (custa ~20 chamadas de IA; rode quando a base crescer):
    python -m backend.rag.build_glossary
"""
from __future__ import annotations

import asyncio
import json
import re
import sys
from pathlib import Path

OUT = Path(__file__).with_name("glossario_en.json")
BATCH = 40

SYSTEM = """Você conhece Stardew Valley em inglês e em português do Brasil.
Recebe títulos de páginas da wiki oficial em PT-BR. Para cada um, diga o nome
OFICIAL em inglês da mesma coisa (como aparece no jogo/na wiki em inglês).
Use null quando: não tiver certeza; não for algo do jogo com nome próprio
(páginas de lista, guias, diálogos, versões, categorias); ou o nome for igual
nos dois idiomas. Responda SOMENTE um JSON numa linha: {"título PT": "English name" ou null, ...}"""


def page_titles() -> list[str]:
    from backend.db.pinecone_db import get_index

    idx = get_index()
    firsts: list[str] = []
    for ids in idx.list(limit=100):
        firsts += [i for i in ids if i.endswith("::c1")]
    titles: set[str] = set()
    for i in range(0, len(firsts), 100):
        for v in idx.fetch(ids=firsts[i:i + 100]).vectors.values():
            t = (v.metadata or {}).get("title")
            if t:
                titles.add(t)
    return sorted(titles)


_PAIR = re.compile(r'"((?:[^"\\]|\\.)+)"\s*:\s*(null|"((?:[^"\\]|\\.)*)")')


def _parse(raw: str) -> dict:
    """Par a par (não json.loads): resposta cortada no meio perde só o fim."""
    def unq(s: str) -> str:
        try:
            return json.loads(f'"{s}"')
        except json.JSONDecodeError:
            return s.replace("\\'", "'").replace('\\"', '"')

    out: dict = {}
    for m in _PAIR.finditer(raw):
        out[unq(m.group(1))] = None if m.group(2) == "null" else unq(m.group(3))
    return out


def clean_pairs(answers: dict, titles: list[str]) -> dict[str, str]:
    """en → pt, só com título PT real, nome em inglês plausível e sem
    ambiguidade (o mesmo inglês pra dois títulos sai)."""
    known = set(titles)
    out: dict[str, str] = {}
    clash: set[str] = set()
    for pt, en in answers.items():
        if pt not in known or not isinstance(en, str):
            continue
        en = en.strip()
        if len(en) < 3 or en.lower() == pt.lower() or not re.search(r"[A-Za-z]", en):
            continue
        key = en.lower()
        if key in out and out[key] != pt:
            clash.add(key)
        out.setdefault(key, pt)
    for k in clash:
        out.pop(k, None)
    return dict(sorted(out.items()))


async def translate(titles: list[str]) -> dict:
    from backend.llm import get_llm

    llm = get_llm()
    answers: dict = {}

    async def ask(chunk: list[str]) -> None:
        try:
            raw = await llm.complete(
                system=SYSTEM, user="\n".join(chunk), max_tokens=4000, temperature=0
            )
            got = {k: v for k, v in _parse(raw).items() if k in chunk}
        except Exception as e:  # noqa: BLE001
            print(f"[glossário] lote de {len(chunk)} falhou: {type(e).__name__}")
            got = {}
        # Resposta cortada ou JSON quebrado: tenta de novo em lotes menores.
        if len(got) < len(chunk) // 2 and len(chunk) > 12:
            half = len(chunk) // 2
            await ask(chunk[:half])
            await ask(chunk[half:])
            return
        answers.update(got)

    for i in range(0, len(titles), BATCH):
        chunk = titles[i:i + BATCH]
        before = sum(isinstance(v, str) for v in answers.values())
        await ask(chunk)
        named = sum(isinstance(v, str) for v in answers.values()) - before
        print(f"[glossário] {i + len(chunk)}/{len(titles)} títulos ({named} com nome em inglês)")
    return answers


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    titles = page_titles()
    print(f"[glossário] {len(titles)} páginas na base")
    pairs = clean_pairs(asyncio.run(translate(titles)), titles)
    OUT.write_text(json.dumps(pairs, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"[glossário] {len(pairs)} pares em {OUT}")


if __name__ == "__main__":
    main()
