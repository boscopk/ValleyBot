"""HTML da wiki -> texto limpo, preservando estrutura útil.

Recebe o HTML de `action=parse&prop=text` (começa no `.mw-parser-output`, sem o
wrapper `#mw-content-text`).

O texto de saída mantém:
- linhas de seção no formato `## Título` / `### Subtítulo` (o chunker usa isso para
  dar contexto e para não deixar um chunk atravessar seções);
- tabelas de dados convertidas para markdown **na posição original** — assim a
  tabela de presentes de um aldeão fica embaixo do cabeçalho "Presentear", e não
  solta no fim da página sem contexto nenhum.
"""
from __future__ import annotations

import re

from bs4 import BeautifulSoup, NavigableString

# Blocos que não são conteúdo: navegação, TOC, edição, referências, rodapés.
_DROP_SELECTORS = (
    "#toc, .toc, #navbox, .navbox, [role='navigation'], .mw-editsection, "
    ".mw-jump-link, .reference, .noprint, .mw-empty-elt, .navbar, "
    "#catlinks, .printfooter, .mw-references-wrap, script, style, sup.reference"
)

MIN_WORDS = 40

# Sentinelas (caracteres de controle que não aparecem no texto da wiki) para
# marcar cabeçalhos e tabelas antes do get_text() achatar os espaços em branco.
_H = "␟"
_T = "␞"


def _words(text: str) -> list[str]:
    return re.findall(r"\S+", text or "")


def _strip_hidden(node) -> None:
    """Remove elementos com `display:none` inline — a wiki esconde ali lixo de
    template (ex.: `data-sort-value="500">`) que o navegador nunca mostra."""
    for el in node.select("[style]"):
        style = (el.get("style") or "").replace(" ", "").lower()
        if "display:none" in style or "visibility:hidden" in style:
            el.decompose()


def table_to_markdown(table) -> str:
    rows: list[str] = []
    for tr in table.select("tr"):
        cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
        if any(cells):
            rows.append("| " + " | ".join(cells) + " |")
    return "\n".join(rows)


def extract_text(html: str) -> str:
    """Texto limpo da página. '' se for stub (< MIN_WORDS palavras)."""
    soup = BeautifulSoup(html, "html.parser")
    content = soup.select_one(".mw-parser-output") or soup

    _strip_hidden(content)
    for el in content.select(_DROP_SELECTORS):
        el.decompose()

    for h in content.find_all(["h2", "h3", "h4"]):
        level = int(h.name[1])
        label = h.get_text(" ", strip=True)
        h.replace_with(NavigableString(f"{_H}{level}{_H}{label}{_H}"))

    for table in content.select("table.wikitable"):
        try:
            md = table_to_markdown(table)
        except Exception:  # noqa: BLE001
            md = ""
        table.replace_with(NavigableString(f"{_T}{md}{_T}"))

    text = content.get_text(" ", strip=True)

    # Restaura a estrutura a partir das sentinelas.
    text = re.sub(
        rf"\s*{_H}(\d){_H}(.*?){_H}\s*",
        lambda m: "\n" + "#" * int(m.group(1)) + " " + m.group(2).strip() + "\n",
        text,
    )
    text = re.sub(rf"\s*{_T}\s*", "\n", text)

    text = re.sub(r'\s*data-sort-value="[^"]*"\s*>?\s*', " ", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()

    text = _dedup_lines(text)
    if len(_words(text)) < MIN_WORDS:
        return ""
    return text


def _dedup_lines(text: str) -> str:
    """Descarta linhas de tabela repetidas (a wiki serve versão wide e narrow; o
    texto renderizado traz as duas)."""
    seen: set[str] = set()
    out: list[str] = []
    for line in text.splitlines():
        key = line.strip()
        if key.startswith("|") and key in seen:
            continue
        if key.startswith("|"):
            seen.add(key)
        out.append(line)
    return "\n".join(out)
