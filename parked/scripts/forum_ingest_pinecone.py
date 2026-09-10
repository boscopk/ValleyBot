# backend/scripts/forum_ingest_pinecone.py
import sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import os, re, json, time, argparse, pathlib as pl, hashlib
from typing import List, Dict, Any, Iterable, Optional

# importar o preview scraper
from backend.scripts.forum_scrape_preview import run_preview as run_preview_scraper

from sentence_transformers import SentenceTransformer
import numpy as np
from backend.db.pinecone_db import ensure_index_exists, upsert_embeddings, get_index

DEFAULT_PREVIEW_DIR = "backend/data/forum_preview/guides-resources"
CRAWL_PAGES         = 11
THREAD_PAGES        = 3
MAX_POSTS_PER_TH    = 60

CHUNK_MAX_WORDS     = 180
CHUNK_OVERLAP_WORDS = 30

BATCH_SIZE          = 100
UPSERT_SLEEP_SEC    = 0.2

def _log(msg: str): print(msg, flush=True)

def _read_txt_files(root: str) -> List[pl.Path]:
    p = pl.Path(root)
    if not p.exists():
        raise SystemExit(f"[ERR] Diretório não encontrado: {root}")
    files = sorted([f for f in p.glob("*.txt") if f.is_file()])
    if not files:
        _log(f"[WARN] Sem arquivos .txt em {root}")
    return files

def _parse_header_and_body(text: str) -> Dict[str, Any]:
    lines = text.splitlines()
    data = {"title": "", "url": "", "category": "", "posts": []}
    i = 0
    if i < len(lines) and lines[i].startswith("#"):
        data["title"] = lines[i].lstrip("#").strip(); i += 1
    if i < len(lines) and "Source:" in lines[i]:
        m = re.search(r"Category:\s*([^\|]+)", lines[i], re.I)
        if m: data["category"] = m.group(1).strip(); i += 1
    if i < len(lines) and lines[i].startswith("URL:"):
        data["url"] = lines[i].split("URL:", 1)[1].strip(); i += 1
    if i < len(lines) and lines[i].startswith("Posts:"):
        i += 1
    if i < len(lines) and not lines[i].strip():
        i += 1

    buff, current = [], None
    def flush():
        nonlocal current, buff
        if current is not None:
            body = "\n".join(buff).strip()
            if body:
                current["text"] = body
                data["posts"].append(current)
        current, buff = None, []

    while i < len(lines):
        line = lines[i]
        if line.startswith("## Post "):
            flush()
            m = re.match(r"## Post\s+(\d+)\s+—\s+(.*?)\s+—\s+(.*)$", line)
            if m:
                current = {"index": int(m.group(1)), "author": m.group(2).strip(), "date": m.group(3).strip(), "text": ""}
            else:
                current = {"index": None, "author": "", "date": "", "text": ""}
        elif line.strip() == "---":
            flush()
        else:
            buff.append(line)
        i += 1
    flush()
    return data

def _words(text: str): 
    return re.findall(r"\S+", text or "")

def _chunk_text(text: str, max_words: int, overlap: int) -> List[str]:
    w = _words(text)
    if not w: return []
    if len(w) <= max_words: return [" ".join(w)]
    chunks, start = [], 0
    while start < len(w):
        end = min(start + max_words, len(w))
        chunks.append(" ".join(w[start:end]))
        if end == len(w): break
        start = max(0, end - overlap)
    return chunks

def _short_hash(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:10]

def _prepare_vectors(doc: Dict[str, Any], model) -> List[Dict[str, Any]]:
    vectors: List[Dict[str, Any]] = []
    url_hash = _short_hash(doc.get("url", "") or doc.get("title", ""))
    for p in doc.get("posts", []):
        body = (p.get("text") or "").strip()
        if not body: continue
        chunks = _chunk_text(body, CHUNK_MAX_WORDS, CHUNK_OVERLAP_WORDS)
        if not chunks: continue
        embs = model.encode(chunks, show_progress_bar=False)
        for ci, (chunk, emb) in enumerate(zip(chunks, embs), start=1):
            vid = f"forum::{url_hash}::p{p.get('index') or 0}::c{ci}"
            vectors.append({
                "id": vid,
                "values": emb.tolist() if isinstance(emb, np.ndarray) else list(emb),
                "metadata": {
                    "source": "forum",
                    "category": (doc.get("category") or "guides-resources").strip(),
                    "title": doc.get("title") or "",
                    "url": doc.get("url") or "",
                    "post_index": p.get("index"),
                    "author": p.get("author"),
                    "date": p.get("date"),
                    "lang": "en",
                    "chunk_len_words": len(_words(chunk)),
                    "text": chunk
                }
            })
    return vectors

def _batched(it, size: int):
    batch = []
    for x in it:
        batch.append(x)
        if len(batch) >= size:
            yield batch
            batch = []
    if batch: 
        yield batch

def ingest_from_dir(preview_dir: str):
    _log(f"[LOAD] lendo .txt em: {preview_dir}")
    files = _read_txt_files(preview_dir)
    if not files:
        _log("[WARN] nenhum .txt encontrado; nada a fazer.")
        return
    _log("[EMB] carregando modelo de embeddings (MiniLM-L6-v2)…")
    model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    _log("[PC] garantindo índice Pinecone…")
    ensure_index_exists(dimension=384)
    _ = get_index()

    total = 0
    for f in files:
        text = f.read_text(encoding="utf-8")
        doc  = _parse_header_and_body(text)
        vectors = _prepare_vectors(doc, model)
        if not vectors:
            _log(f"[SKIP] {f.name}: sem vetores.")
            continue
        _log(f"[UP] {f.name}: {len(vectors)} vetores")
        for batch in _batched(vectors, BATCH_SIZE):
            ok = upsert_embeddings(batch)
            if not ok:
                _log("[WARN] falha em upsert; continuando…")
            total += len(batch)
            time.sleep(UPSERT_SLEEP_SEC)
    _log(f"[DONE] total enviado: {total} vetores.")

def main():
    ap = argparse.ArgumentParser(description="Ingestão de .txt do fórum para Pinecone (com scrape-first opcional)")
    ap.add_argument("--scrape-first", action="store_true", help="raspa Guides & Resources antes de ingerir")
    ap.add_argument("--pages", type=int, default=CRAWL_PAGES)
    ap.add_argument("--thread-pages", type=int, default=THREAD_PAGES)
    ap.add_argument("--max-posts", type=int, default=MAX_POSTS_PER_TH)
    ap.add_argument("--preview-dir", default=DEFAULT_PREVIEW_DIR)
    args = ap.parse_args()

    if args.scrape_first:
        print(f"[SCRAPE] Guides & Resources: pages={args.pages}, thread_pages={args.thread_pages}, max_posts={args.max_posts}")
        run_preview_scraper(
            output_dir=os.path.dirname(args.preview_dir),
            category="guides-resources",
            pages_per_category=args.pages,
            max_thread_pages=args.thread_pages,
            max_posts_per_thread=args.max_posts,
            single_thread=None,
            include_sticky=False,
        )

    ingest_from_dir(args.preview_dir)

if __name__ == "__main__":
    main()
