"""Cliente mínimo da MediaWiki API da Stardew Valley Wiki (PT).

Enumera páginas de conteúdo (namespace 0) e baixa o HTML renderizado de cada uma.
Não lista de URLs na mão — a fonte da verdade é `list=allpages`.
"""
from __future__ import annotations

import random
import time
from typing import Iterator
from urllib.parse import quote

import requests

from backend.config import settings

API = "https://pt.stardewvalleywiki.com/mediawiki/api.php"
PAGE_URL_BASE = "https://pt.stardewvalleywiki.com/"

RETRY = 3
TIMEOUT = 30

# Títulos que não são conteúdo de jogo. Comparação case-insensitive por substring.
DENY_SUBSTRINGS = (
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


def _headers() -> dict[str, str]:
    return {"User-Agent": settings.INGEST_USER_AGENT}


def is_denied(title: str) -> bool:
    low = title.lower()
    return any(s in low for s in DENY_SUBSTRINGS)


def page_url(title: str) -> str:
    return PAGE_URL_BASE + quote(title.replace(" ", "_"))


def _get_json(params: dict) -> dict:
    params = {**params, "format": "json"}
    last_err: Exception | None = None
    for attempt in range(RETRY):
        try:
            resp = requests.get(API, params=params, headers=_headers(), timeout=TIMEOUT)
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


def iter_all_page_titles(namespace: int = 0, sleep: float = 0.6) -> Iterator[str]:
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
            }
        )
        for page in data.get("query", {}).get("allpages", []):
            title = page.get("title", "")
            if title and not is_denied(title):
                yield title
        cont = data.get("continue", {})
        if not cont:
            break
        time.sleep(random.uniform(sleep, sleep * 1.6))


def fetch_page_html(title: str, sleep: float = 0.6) -> tuple[str, str, str] | None:
    """Devolve (título canônico, url, html do corpo) ou None se a página sumiu."""
    data = _get_json(
        {
            "action": "parse",
            "page": title,
            "prop": "text",
            "redirects": 1,
        }
    )
    parse = data.get("parse")
    if not parse:
        return None
    canonical = parse.get("title", title)
    html = parse.get("text", {}).get("*", "")
    if not html:
        return None
    time.sleep(random.uniform(sleep, sleep * 1.6))
    return canonical, page_url(canonical), html
