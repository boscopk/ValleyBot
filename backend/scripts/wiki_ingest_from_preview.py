# backend/scripts/wiki_ingest_from_preview.py
import os, re, argparse, hashlib
from typing import List, Dict, Any

from sentence_transformers import SentenceTransformer
import numpy as np

# seus helpers Pinecone
from backend.db.pinecone_db import ensure_index_exists, upsert_embeddings

BASE_DIR    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREVIEW_DIR = os.path.join(BASE_DIR, "data", "wiki_preview", "new")

CHUNK_MAX_WORDS     = 350
CHUNK_OVERLAP_WORDS = 40
BATCH_SIZE          = 100

def _words(t: str) -> List[str]:
    import re
    return re.findall(r"\S+", t or "")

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

def _short_sha(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:10]

def _parse_header(path: str) -> Dict[str, Any]:
    """
    Lê as 3 primeiras linhas do preview:
      # Título
      Source: wiki | Category: auto
      URL: https://...
    """
    meta = {"title": "", "url": ""}
    with open(path, "r", encoding="utf-8") as f:
        lines = [next(f, "").rstrip("\n") for _ in range(3)]
        body  = f.read()
    if lines and lines[0].startswith("#"):
        meta["title"] = lines[0].lstrip("#").strip()
    if len(lines) >= 3 and lines[2].startswith("URL:"):
        meta["url"] = lines[2].split("URL:", 1)[1].strip()
    return meta, body

def _prepare_vectors(title: str, url: str, body: str, model) -> List[Dict[str, Any]]:
    vectors = []
    chunks = _chunk_text(body, CHUNK_MAX_WORDS, CHUNK_OVERLAP_WORDS)
    if not chunks:
        return vectors
    embs = model.encode(chunks, show_progress_bar=False)
    base_id = _short_sha(url or title)
    for i, (ch, emb) in enumerate(zip(chunks, embs), start=1):
        vectors.append({
            "id": f"wiki::{base_id}::c{i}",
            "values": emb.tolist() if isinstance(emb, np.ndarray) else list(emb),
            "metadata": {
                "source": "wiki",
                "title": title,
                "url": url,
                "lang": "pt",
                "chunk_index": i,
                "chunk_len_words": len(_words(ch)),
                "text": ch
            }
        })
    return vectors

def main():
    ap = argparse.ArgumentParser(description="Ingere os .txt aprovados da pasta wiki_preview/new no Pinecone.")
    ap.add_argument("--dir", default=PREVIEW_DIR, help="pasta com os .txt de prévia aprovados")
    ap.add_argument("--dry-run", action="store_true", help="apenas mostra o que faria, sem enviar")
    args = ap.parse_args()

    files = [os.path.join(args.dir, f) for f in os.listdir(args.dir) if f.lower().endswith(".txt")]
    if not files:
        print(f"[vazio] sem .txt em {args.dir}")
        return

    print("[emb] carregando MiniLM-L6-v2…")
    model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")

    print("[pc] garantindo índice (dim=384)…")
    ensure_index_exists(dimension=384)

    total_vec = 0
    batch = []
    for path in files:
        meta, body = _parse_header(path)
        vecs = _prepare_vectors(meta["title"], meta["url"], body, model)
        if not vecs:
            print(f"[skip] {os.path.basename(path)} (sem vetores)")
            continue

        print(f"[prep] {os.path.basename(path)} -> {len(vecs)} vetores")
        batch.extend(vecs)
        # descarrega por lote
        while len(batch) >= BATCH_SIZE:
            if not args.dry_run:
                ok = upsert_embeddings(batch[:BATCH_SIZE])
                if not ok:
                    print("[warn] falha ao upsert (lote).")
            total_vec += min(BATCH_SIZE, len(batch))
            batch = batch[BATCH_SIZE:]

    if batch:
        if not args.dry_run:
            ok = upsert_embeddings(batch)
            if not ok:
                print("[warn] falha ao upsert (resto).")
        total_vec += len(batch)

    print(f"[done] vetores enviados: {total_vec} (dry_run={args.dry_run})")

if __name__ == "__main__":
    main()
