# backend/scripts/wiki_ingest_local_chunks.py
import os, re, argparse, hashlib
from typing import List
from sentence_transformers import SentenceTransformer
import numpy as np
from backend.db.pinecone_db import ensure_index_exists, upsert_embeddings

BASE_DIR   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHUNKS_DIR = os.path.join(BASE_DIR, "data", "chunks")

CHUNK_MAX_WORDS     = 350
CHUNK_OVERLAP_WORDS = 40
BATCH_SIZE          = 100

def _words(t: str) -> List[str]:
    return re.findall(r"\S+", t or "")

def _chunk_text(text: str, max_words: int, overlap: int):
    w = _words(text)
    if not w: return []
    if len(w) <= max_words: return [" ".join(w)]
    out, start = [], 0
    while start < len(w):
        end = min(start + max_words, len(w))
        out.append(" ".join(w[start:end]))
        if end == len(w): break
        start = max(0, end - overlap)
    return out

def _short(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:10]

def main():
    ap = argparse.ArgumentParser(description="Ingesta os arquivos existentes em data/chunks/** para Pinecone.")
    ap.add_argument("--dir", default=CHUNKS_DIR, help="pasta raiz dos chunks")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    ensure_index_exists(dimension=384)

    total_vec = 0
    batch = []

    for root, _, files in os.walk(args.dir):
        # categoria é o nome da subpasta imediata de CHUNKS_DIR
        rel = os.path.relpath(root, args.dir)
        category = rel.split(os.sep)[0] if rel != "." else "geral"

        for fname in files:
            if not fname.lower().endswith(".txt"):
                continue
            path = os.path.join(root, fname)
            name = os.path.splitext(fname)[0]
            with open(path, "r", encoding="utf-8") as f:
                raw = f.read()

            # seus arquivos costumam usar separador --- por chunk; se não houver, tratamos como 1 bloco
            parts = [p.strip() for p in raw.split("\n---\n") if p.strip()]
            merged = "\n\n".join(parts)

            chunks = _chunk_text(merged, CHUNK_MAX_WORDS, CHUNK_OVERLAP_WORDS)
            if not chunks:
                print(f"[skip] {path} (vazio)")
                continue

            embs = model.encode(chunks, show_progress_bar=False)
            base_id = _short(f"{category}/{name}")

            vecs = []
            for i, (ch, emb) in enumerate(zip(chunks, embs), start=1):
                vecs.append({
                    "id": f"wiki_local::{base_id}::c{i}",
                    "values": emb.tolist() if isinstance(emb, np.ndarray) else list(emb),
                    "metadata": {
                        "source": "wiki_local",
                        "category": category,
                        "name": name,
                        "lang": "pt",
                        "chunk_index": i,
                        "chunk_len_words": len(_words(ch)),
                        "text": ch
                    }
                })

            print(f"[prep] {os.path.relpath(path, BASE_DIR)} -> {len(vecs)} vetores")
            batch.extend(vecs)

            while len(batch) >= BATCH_SIZE:
                if not args.dry_run:
                    ok = upsert_embeddings(batch[:BATCH_SIZE])
                    if not ok:
                        print("[warn] falha upsert (lote)")
                total_vec += min(BATCH_SIZE, len(batch))
                batch = batch[BATCH_SIZE:]

    if batch:
        if not args.dry_run:
            ok = upsert_embeddings(batch)
            if not ok:
                print("[warn] falha upsert (final)")
        total_vec += len(batch)

    print(f"[done] enviados {total_vec} vetores (dry_run={args.dry_run})")

if __name__ == "__main__":
    main()
