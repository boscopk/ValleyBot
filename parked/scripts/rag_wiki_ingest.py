# backend/scripts/rag_wiki_ingest.py
import sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import os, re, time, json, hashlib, argparse, random
from typing import List, Dict, Any, Iterable, Optional
import requests
from bs4 import BeautifulSoup
from sentence_transformers import SentenceTransformer
import numpy as np

from backend.db.pinecone_db import ensure_index_exists, upsert_embeddings

# -------------------- Config --------------------
UA = {"User-Agent": "ValleyBot/1.0 (+https://example.local)"}
RATE_MIN, RATE_MAX = 0.6, 1.2     # espera aleatória entre requests
RETRY = 3
TIMEOUT = 30

CHUNK_WORDS = 220
CHUNK_OVERLAP = 40
BATCH_SIZE = 100
UPSERT_SLEEP = 0.15
NAMESPACE = "wiki-pt"             # muda se quiser separar por fonte

# Pontos de entrada (podem ser expandidos via --crawl)
SEEDS_DEFAULT = [
    "https://pt.stardewvalleywiki.com/Guia_de_Introdu%C3%A7%C3%A3o",
    "https://pt.stardewvalleywiki.com/O_jogador",
    "https://pt.stardewvalleywiki.com/Controles",
    "https://pt.stardewvalleywiki.com/Energia",
    "https://pt.stardewvalleywiki.com/Sa%C3%BAde",
    "https://pt.stardewvalleywiki.com/Habilidades",
    "https://pt.stardewvalleywiki.com/Ciclo_do_dia",
    "https://pt.stardewvalleywiki.com/Invent%C3%A1rio",
    "https://pt.stardewvalleywiki.com/Agricultura",
    "https://pt.stardewvalleywiki.com/Minera%C3%A7%C3%A3o",
    "https://pt.stardewvalleywiki.com/Pesca",
    "https://pt.stardewvalleywiki.com/Combate",
    "https://pt.stardewvalleywiki.com/Artesanato",
    "https://pt.stardewvalleywiki.com/Cozinha",
    "https://pt.stardewvalleywiki.com/Animais",
    "https://pt.stardewvalleywiki.com/Relacionamentos",
]

# Allow/Deny para o crawler (mantém só páginas de jogo; ignora modding/arquivo/ferramentas)
ALLOW_RE = re.compile(r"^https://pt\.stardewvalleywiki\.com/(?!Especial:|Arquivo:|Mídia:).+")
DENY_SUBSTR = ["Modding", "Tradução", "Tradu%C3%A7%C3%A3o", "Discuss%C3%A3o", "Discussão"]

DATA_DIR = os.path.join(ROOT, "backend", "data")
CACHE_DIR = os.path.join(DATA_DIR, "wiki_cache")
os.makedirs(CACHE_DIR, exist_ok=True)

# -------------------- Utils --------------------
def _sleep():
    time.sleep(random.uniform(RATE_MIN, RATE_MAX))

def _get(url: str) -> Optional[BeautifulSoup]:
    for i in range(RETRY):
        try:
            r = requests.get(url, headers=UA, timeout=TIMEOUT)
            if r.status_code == 200:
                return BeautifulSoup(r.text, "html.parser")
            if r.status_code in (403, 429):
                time.sleep(2 + i)
        except Exception:
            time.sleep(1 + i)
    print(f"[WARN] falha ao baixar: {url}")
    return None

def _hash10(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:10]

def _words(s: str) -> List[str]:
    return re.findall(r"\S+", s or "")

def chunk_text(text: str, max_words=CHUNK_WORDS, overlap=CHUNK_OVERLAP) -> List[str]:
    w = _words(text)
    if not w:
        return []
    if len(w) <= max_words:
        return [" ".join(w)]
    chunks, start = [], 0
    while start < len(w):
        end = min(start + max_words, len(w))
        chunks.append(" ".join(w[start:end]))
        if end == len(w): break
        start = max(0, end - overlap)
    return chunks

def table_to_markdown(table: BeautifulSoup) -> str:
    # monta tabela em markdown simples
    rows = []
    headers = [th.get_text(" ", strip=True) for th in table.select("thead th")]
    if not headers:
        headers = [th.get_text(" ", strip=True) for th in table.select("tr th")]
    if headers:
        rows.append("| " + " | ".join(headers) + " |")
        rows.append("| " + " | ".join(["---"] * len(headers)) + " |")
    for tr in table.select("tbody tr"):
        cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
        if cells:
            rows.append("| " + " | ".join(cells) + " |")
    return "\n".join(rows)

def extract_content(url: str) -> Dict[str, Any]:
    soup = _get(url)
    if not soup: 
        return {}

    title_el = soup.select_one("#firstHeading") or soup.select_one("h1")
    title = title_el.get_text(" ", strip=True) if title_el else url

    content = soup.find("div", {"id": "mw-content-text"})
    if not content:
        return {}

    # remover lixo
    for el in content.select(".toc, .navbox, .mw-editsection, script, style"):
        el.decompose()

    # manter tabelas convertidas
    md_tables = []
    for table in content.select("table.wikitable"):
        try:
            md_tables.append(table_to_markdown(table))
            table.decompose()
        except Exception:
            continue

    text = content.get_text(" ", strip=True)
    full = (text + ("\n\n" + "\n\n".join(md_tables) if md_tables else "")).strip()
    return {"title": title, "url": url, "text": full}

def crawl_from(start_urls: List[str], max_pages: int) -> List[str]:
    seen, q = set(), list(start_urls)
    out = []

    while q and len(out) < max_pages:
        url = q.pop(0)
        if url in seen: 
            continue
        seen.add(url)
        if not ALLOW_RE.match(url) or any(s in url for s in DENY_SUBSTR):
            continue

        out.append(url)
        soup = _get(url)
        if not soup: 
            continue
        for a in soup.select("a[href]"):
            href = a.get("href", "")
            if href.startswith("/"):
                href = "https://pt.stardewvalleywiki.com" + href
            if href.startswith("https://pt.stardewvalleywiki.com/"):
                if href not in seen:
                    q.append(href)
        _sleep()
    return out

def dedup_chunks(chunks: List[str]) -> List[str]:
    seen, out = set(), []
    for c in chunks:
        h = _hash10(c)
        if h not in seen:
            seen.add(h); out.append(c)
    return out

def save_local_cache(all_chunks: List[str]):
    model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    emb = model.encode(all_chunks, show_progress_bar=False)
    np.save(os.path.join(CACHE_DIR, "embeddings.npy"), emb)
    with open(os.path.join(CACHE_DIR, "chunks.json"), "w", encoding="utf-8") as f:
        json.dump(all_chunks, f, ensure_ascii=False, indent=2)
    print(f"[local] cache salvo ({len(all_chunks)} chunks) em backend/data/wiki_cache")

def batched(it: Iterable, n: int):
    buf = []
    for x in it:
        buf.append(x)
        if len(buf) >= n:
            yield buf; buf = []
    if buf:
        yield buf

# -------------------- Ingest --------------------
def ingest_docs(docs: List[Dict[str, Any]]):
    if not docs:
        print("[WARN] nenhum doc para ingerir"); 
        return

    print("[PC] garantindo índice Pinecone…")
    ensure_index_exists(dimension=384)

    model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    total = 0
    for doc in docs:
        text = (doc.get("text") or "").strip()
        if not text:
            continue
        chunks = chunk_text(text)
        chunks = dedup_chunks(chunks)
        if not chunks:
            continue

        embs = model.encode(chunks, show_progress_bar=False)
        url_hash = _hash10(doc["url"])
        vectors = []
        for i, (c, e) in enumerate(zip(chunks, embs), start=1):
            vectors.append({
                "id": f"wiki::{url_hash}::c{i}",
                "values": e.tolist() if isinstance(e, np.ndarray) else list(e),
                "metadata": {
                    "source": "wiki",
                    "namespace": NAMESPACE,
                    "lang": "pt",
                    "title": doc["title"],
                    "url": doc["url"],
                    "chunk_index": i,
                    "chunk_len_words": len(_words(c)),
                    "text": c
                }
            })

        for batch in batched(vectors, BATCH_SIZE):
            ok = upsert_embeddings(batch)   # usa seu helper
            if not ok:
                print("[WARN] upsert falhou; seguindo…")
            total += len(batch)
            time.sleep(UPSERT_SLEEP)
    print(f"[DONE] enviados {total} vetores para Pinecone (namespace={NAMESPACE}).")

# -------------------- CLI --------------------
def main():
    ap = argparse.ArgumentParser(description="Ingestão da Wiki PT -> Pinecone (texto + tabelas)")
    ap.add_argument("--start-urls", nargs="*", default=SEEDS_DEFAULT, help="URLs iniciais")
    ap.add_argument("--crawl", action="store_true", help="Ativa crawl guiado (respeita allow/deny)")
    ap.add_argument("--max-pages", type=int, default=40, help="Máximo de páginas a coletar no crawl")
    ap.add_argument("--only", nargs="*", help="Ingere somente estas URLs (ignora crawl/start-urls)")
    ap.add_argument("--no-cache", action="store_true", help="Não salva cache local")
    args = ap.parse_args()

    if args.only:
        targets = args.only
    elif args.crawl:
        print(f"[CRAWL] coletando até {args.max_pages} páginas a partir de {len(args.start_urls)} seeds…")
        targets = crawl_from(args.start_urls, args.max_pages)
        print(f"[CRAWL] {len(targets)} páginas coletadas.")
    else:
        targets = args.start_urls

    docs = []
    for u in targets:
        doc = extract_content(u)
        if not doc:
            continue
        docs.append(doc)
        _sleep()

    ingest_docs(docs)

    if not args.no_cache:
        # cache com todos os chunks planos
        plain = []
        for d in docs:
            for c in chunk_text(d["text"]):
                plain.append(c)
        save_local_cache(plain)

if __name__ == "__main__":
    main()
