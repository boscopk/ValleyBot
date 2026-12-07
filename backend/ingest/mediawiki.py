"""Cliente mínimo da MediaWiki API — wiki oficial (PT) e wikis de mods (Fandom).

Enumera páginas de conteúdo (namespace 0) e baixa o HTML renderizado de cada uma.
Não lista de URLs na mão — a fonte da verdade é `list=allpages`.

Cada wiki é um `Wiki` em `WIKIS`: a oficial em PT vai pro namespace padrão do
Pinecone; cada mod vai pro seu namespace (`sve`, `rsv`), assim a busca do jogo
base nunca mistura conteúdo de mod.
"""
from __future__ import annotations

import random
import re
import time
from dataclasses import dataclass
from typing import Iterator
from urllib.parse import quote

import requests

from backend.config import settings

RETRY = 3
TIMEOUT = 30


@dataclass(frozen=True)
class Wiki:
    key: str                 # "pt" (oficial) | "sve" | "rsv" — também o `source` no metadata
    label: str               # rótulo curto mostrado no material/fontes
    name: str                # nome completo do mod/wiki
    api: str
    page_url_base: str
    namespace: str | None    # namespace do Pinecone (None = padrão)
    lang: str
    deny_substrings: tuple[str, ...] = ()
    deny_titles: tuple[str, ...] = ()

    def is_denied(self, title: str) -> bool:
        low = title.lower()
        if low in self.deny_titles:
            return True
        if _CYRILLIC.search(title):  # traduções russas que moram no namespace 0
            return True
        return any(s in low for s in self.deny_substrings)

    def page_url(self, title: str) -> str:
        return self.page_url_base + quote(title.replace(" ", "_"))


_CYRILLIC = re.compile(r"[Ѐ-ӿ]")

# Títulos que não são conteúdo de jogo. Comparação case-insensitive por substring.
_PT_DENY = (
    "modding",
    "tradução",
    "traducao",
    "discussão:",
    "predefinição:",
    "mediawiki:",
    "categoria:",
    "ajuda:",
    "usuário:",
    "usuario:",
    "arquivo:",
    "especial:",
    "stardew valley wiki:",
)

# Fandom: o namespace 0 já exclui Template:/File:/etc., mas sobram páginas de
# manutenção, documentação de template, changelog e traduções.
_FANDOM_DENY = ("/doc", "template", "testpage")
_FANDOM_DENY_TITLES = (
    "directory",
    "file",
    "parseinputvalues",
    "bug tracker",
    "version history",
    "version history (1.x.x)",
    "stardew valley expanded português",
    "sve rus",
)

PT = Wiki(
    key="pt",
    label="Wiki",
    name="Stardew Valley Wiki (PT)",
    api="https://pt.stardewvalleywiki.com/mediawiki/api.php",
    page_url_base="https://pt.stardewvalleywiki.com/",
    namespace=None,
    lang="pt",
    deny_substrings=_PT_DENY,
)

SVE = Wiki(
    key="sve",
    label="SVE",
    name="Stardew Valley Expanded",
    api="https://stardew-valley-expanded.fandom.com/api.php",
    page_url_base="https://stardew-valley-expanded.fandom.com/wiki/",
    namespace="sve",
    lang="en",
    deny_substrings=_FANDOM_DENY,
    deny_titles=_FANDOM_DENY_TITLES,
)

RSV = Wiki(
    key="rsv",
    label="Ridgeside",
    name="Ridgeside Village",
    api="https://ridgeside.fandom.com/api.php",
    page_url_base="https://ridgeside.fandom.com/wiki/",
    namespace="rsv",
    lang="en",
    deny_substrings=_FANDOM_DENY,
    deny_titles=_FANDOM_DENY_TITLES,
)

WIKIS: dict[str, Wiki] = {w.key: w for w in (PT, SVE, RSV)}
MOD_WIKIS: dict[str, Wiki] = {k: w for k, w in WIKIS.items() if w.namespace}


def _headers() -> dict[str, str]:
    return {"User-Agent": settings.INGEST_USER_AGENT}


# Compat: chamadas antigas sem `wiki` continuam valendo pra wiki PT.
def is_denied(title: str, wiki: Wiki = PT) -> bool:
    return wiki.is_denied(title)


def page_url(title: str, wiki: Wiki = PT) -> str:
    return wiki.page_url(title)


def _get_json(params: dict, wiki: Wiki = PT) -> dict:
    params = {**params, "format": "json"}
    last_err: Exception | None = None
    for attempt in range(RETRY):
        try:
            resp = requests.get(wiki.api, params=params, headers=_headers(), timeout=TIMEOUT)
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code in (403, 429, 503):
                time.sleep(2 + attempt * 2)
                continue
            resp.raise_for_status()
        except Exception as e:  # noqa: BLE001
            last_err = e
            time.sleep(1 + attempt)
    raise RuntimeError(f"MediaWiki API falhou ({params.get('action')}): {last_err}")


def iter_all_page_titles(
    namespace: int = 0, sleep: float = 0.6, wiki: Wiki = PT
) -> Iterator[str]:
    """Gera os títulos de todas as páginas do namespace, seguindo a paginação.

    Já filtra os títulos da deny list.
    """
    cont: dict = {}
    while True:
        data = _get_json(
            {
                "action": "query",
                "list": "allpages",
                "apnamespace": namespace,
                "aplimit": "500",
                "apfilterredir": "nonredirects",
                **cont,
            },
            wiki,
        )
        for page in data.get("query", {}).get("allpages", []):
            title = page.get("title", "")
            if title and not wiki.is_denied(title):
                yield title
        cont = data.get("continue", {})
        if not cont:
            break
        time.sleep(random.uniform(sleep, sleep * 1.6))


def fetch_page_html(
    title: str, sleep: float = 0.6, wiki: Wiki = PT
) -> tuple[str, str, str] | None:
    """Devolve (título canônico, url, html do corpo) ou None se a página sumiu."""
    data = _get_json(
        {
            "action": "parse",
            "page": title,
            "prop": "text",
            "redirects": 1,
        },
        wiki,
    )
    parse = data.get("parse")
    if not parse:
        return None
    canonical = parse.get("title", title)
    html = parse.get("text", {}).get("*", "")
    if not html:
        return None
    time.sleep(random.uniform(sleep, sleep * 1.6))
    return canonical, wiki.page_url(canonical), html
