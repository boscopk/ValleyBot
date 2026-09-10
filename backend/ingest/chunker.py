"""Chunker único do projeto (antes havia dois, em conflito).

- Respeita as seções (`## ...` que o `clean.py` emite): um chunk não atravessa
  cabeçalho de seção.
- Não parte no meio de uma tabela markdown (linhas `| ... |` ficam juntas).
- Prefixa cada chunk com `Página › Seção` — sem isso, um chunk lá no meio de uma
  página longa (ex.: a tabela de presentes na página da Abigail) não carrega o
  nome do aldeão nem o assunto, e a busca vetorial não acha.
- Dentro da seção, agrupa frases inteiras até um teto de palavras, com overlap.
"""
from __future__ import annotations

import re

from backend.config import settings

_nltk_ready = False


def _ensure_nltk() -> None:
    global _nltk_ready
    if _nltk_ready:
        return
    import nltk

    for pkg in ("punkt", "punkt_tab"):  # NLTK >= 3.8.2 usa punkt_tab
        try:
            nltk.download(pkg, quiet=True)
        except Exception:  # noqa: BLE001
            pass
    _nltk_ready = True


def _sentences(text: str) -> list[str]:
    _ensure_nltk()
    import nltk

    try:
        return nltk.sent_tokenize(text, language="portuguese")
    except Exception:  # noqa: BLE001
        return nltk.sent_tokenize(text)


def _words(text: str) -> list[str]:
    return re.findall(r"\S+", text or "")


def _split_sections(text: str) -> list[tuple[str, str]]:
    """Quebra o texto em (caminho_da_seção, corpo). O caminho acumula os níveis
    de `##` mais recentes, ex.: 'Presentear › Ama'."""
    sections: list[tuple[str, str]] = []
    stack: list[str] = []
    buf: list[str] = []

    def flush() -> None:
        body = "\n".join(buf).strip()
        if body:
            sections.append((" › ".join(stack), body))
        buf.clear()

    for line in text.splitlines():
        m = re.match(r"^(#{2,4})\s+(.*)$", line.strip())
        if m:
            flush()
            level = len(m.group(1)) - 2  # ## -> 0
            stack[:] = stack[:level]
            stack.append(m.group(2).strip())
        else:
            buf.append(line)
    flush()
    return sections or [("", text.strip())]


def _blocks(body: str) -> list[tuple[str, bool]]:
    """Divide o corpo de uma seção em blocos (texto, is_tabela). Linhas `| ... |`
    consecutivas viram um bloco único e indivisível."""
    blocks: list[tuple[str, bool]] = []
    table_buf: list[str] = []

    def flush_table() -> None:
        if table_buf:
            blocks.append(("\n".join(table_buf), True))
            table_buf.clear()

    for line in body.splitlines():
        if line.lstrip().startswith("|"):
            table_buf.append(line.strip())
        else:
            flush_table()
            if line.strip():
                blocks.append((line.strip(), False))
    flush_table()
    return blocks


def _table_units(table: str, max_words: int) -> list[str]:
    """Uma tabela vira 1 unidade — a não ser que seja grande demais; aí quebra em
    grupos de linhas, repetindo a linha de cabeçalho em cada pedaço."""
    rows = [r for r in table.splitlines() if r.strip()]
    if not rows or len(_words(table)) <= max(max_words, 1):
        return [table]
    header = rows[0]
    body_rows = rows[1:] if len(rows) > 1 else rows
    units: list[str] = []
    cur: list[str] = [header]
    cur_w = len(_words(header))
    for row in body_rows:
        rw = len(_words(row))
        if cur_w + rw > max_words and len(cur) > 1:
            units.append("\n".join(cur))
            cur = [header]
            cur_w = len(_words(header))
        cur.append(row)
        cur_w += rw
    if len(cur) > 1:
        units.append("\n".join(cur))
    return units


def chunk(
    text: str,
    title: str | None = None,
    max_words: int | None = None,
    overlap: int | None = None,
) -> list[str]:
    max_words = max_words or settings.INGEST_CHUNK_WORDS
    overlap = settings.INGEST_CHUNK_OVERLAP if overlap is None else overlap
    if not text or not text.strip():
        return []

    out: list[str] = []
    for section_path, body in _split_sections(text):
        prefix_parts = [p for p in (title, section_path) if p]
        prefix = (" › ".join(prefix_parts) + "\n") if prefix_parts else ""

        pending: list[str] = []  # palavras acumuladas do chunk atual
        for block, is_table in _blocks(body):
            units = _table_units(block, max_words) if is_table else _sentences(block)
            for unit in units:
                uw = _words(unit)
                if not uw:
                    continue
                if pending and len(pending) + len(uw) > max_words:
                    out.append(prefix + " ".join(pending))
                    tail = pending[-overlap:] if overlap and not is_table else []
                    pending = list(tail)
                if len(uw) > max_words and not is_table:
                    for i in range(0, len(uw), max_words):
                        out.append(prefix + " ".join(uw[i : i + max_words]))
                    pending = []
                    continue
                pending.extend(uw)
        if pending and (len(pending) > (overlap or 0) or len(out) == 0 or not overlap):
            out.append(prefix + " ".join(pending))

    return [c for c in out if len(_words(c)) >= 5]
