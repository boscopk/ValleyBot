"""Orquestração da ingestão: enumera -> baixa -> limpa -> chunka -> embeda -> upsert.

`run(dry_run=True)` não toca em rede de saída para o Pinecone: só grava os chunks
em disco para revisão. `run()` de verdade faz wipe total do índice antes de
reconstruir (com confirmação, a menos que `assume_yes=True`).

O rebuild real é resiliente: uma página que falha (fetch/parse) é contada e
pulada, não aborta o processo — porque nesse ponto o índice já foi zerado.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

from backend.config import settings
from backend.ingest import clean, mediawiki
from backend.ingest.chunker import chunk

DEFAULT_OUT = Path("backend/data/ingest_preview")
UPSERT_BATCH = 100          # teto de vetores por request ao Pinecone
FLUSH_EVERY = 200           # embeda/envia quando o buffer passa disso
UPSERT_SLEEP = 0.15


def _slug(title: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return s[:80] or "page"


def _hash10(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:10]


def _word_count(text: str) -> int:
    return len(re.findall(r"\S+", text))


def _iter_titles(
    limit: int | None, only: list[str] | None, sleep: float, wiki: mediawiki.Wiki
):
    if only:
        yield from only
        return
    n = 0
    try:
        for title in mediawiki.iter_all_page_titles(sleep=sleep, wiki=wiki):
            yield title
            n += 1
            if limit and n >= limit:
                return
    except Exception as e:  # noqa: BLE001
        print(f"[erro] enumeração de títulos interrompida após {n}: {e}")


def run(
    *,
    dry_run: bool = False,
    limit: int | None = None,
    only: list[str] | None = None,
    no_wipe: bool = False,
    assume_yes: bool = False,
    out_dir: str | Path = DEFAULT_OUT,
    sleep: float = 0.6,
    wiki: str = "pt",
) -> dict:
    """`wiki="pt"` reconstrói o índice inteiro (wiki oficial, namespace padrão).
    `wiki="sve"|"rsv"` só mexe no namespace daquele mod: o wipe apaga os vetores
    do namespace, nunca o índice."""
    try:  # títulos da wiki têm acento; console cp1252 no Windows quebraria o print
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    started = time.time()
    out_path = Path(out_dir)
    w = mediawiki.WIKIS[wiki]
    is_mod = w.namespace is not None

    if dry_run:
        out_path.mkdir(parents=True, exist_ok=True)
        for stale in out_path.glob("*.json"):
            stale.unlink()
        print(f"[dry-run] chunks vão para {out_path}/ — nada será enviado ao Pinecone.")
    else:
        from backend.db.pinecone_db import delete_index, ensure_index_exists, wipe_index
        from backend.rag.embeddings import dimension

        if not no_wipe and is_mod:
            if not assume_yes:
                resp = input(
                    f"Isto APAGA os vetores do namespace '{w.namespace}' ({w.name}) "
                    "e reconstrói. O jogo base não é tocado. Continuar? [y/N] "
                )
                if resp.strip().lower() not in ("y", "yes", "s", "sim"):
                    print("Abortado.")
                    return {"aborted": True}
            ensure_index_exists(dimension=dimension())
            wipe_index(w.namespace)
        elif not no_wipe:
            if not assume_yes:
                resp = input(
                    "Isto APAGA todos os vetores do índice "
                    f"'{settings.PINECONE_INDEX_NAME}' e reconstrói do zero — inclusive os "
                    "namespaces dos mods (rode `--wiki sve` e `--wiki rsv` de novo depois). "
                    "Continuar? [y/N] "
                )
                if resp.strip().lower() not in ("y", "yes", "s", "sim"):
                    print("Abortado.")
                    return {"aborted": True}
            # Apaga o índice inteiro (não só os vetores): se a dimensão do
            # embedding mudou desde a última ingestão, um upsert na dimensão
            # nova falha contra um índice criado com a dimensão antiga.
            delete_index()
            ensure_index_exists(dimension=dimension())
        else:
            ensure_index_exists(dimension=dimension())

    pages = 0
    skipped = 0
    errors = 0
    total_chunks = 0
    total_vectors = 0
    failed_vectors = 0
    word_hist: Counter[int] = Counter()
    pending: list[dict] = []

    def flush_pending() -> None:
        nonlocal total_vectors, failed_vectors, pending
        if dry_run or not pending:
            pending = []
            return
        from backend.db.pinecone_db import upsert_embeddings
        from backend.rag.embeddings import embed_batch

        try:
            values = asyncio.run(embed_batch([p["_text"] for p in pending]))
        except Exception as e:  # noqa: BLE001
            print(f"[erro] embed_batch falhou ({len(pending)} chunks perdidos): {e}")
            failed_vectors += len(pending)
            pending = []
            return

        vectors = [
            {
                "id": p["_id"],
                "values": v,
                "metadata": {
                    "text": p["_text"],
                    "title": p["title"],
                    "url": p["url"],
                    "source": "wiki" if not is_mod else w.key,
                    "lang": w.lang,
                    "chunk_index": p["chunk_index"],
                },
            }
            for p, v in zip(pending, values)
        ]
        for i in range(0, len(vectors), UPSERT_BATCH):
            sub = vectors[i : i + UPSERT_BATCH]
            if upsert_embeddings(sub, namespace=w.namespace):
                total_vectors += len(sub)
            else:
                failed_vectors += len(sub)
            time.sleep(UPSERT_SLEEP)
        print(f"  [pinecone] enviados {total_vectors} vetores (falhas: {failed_vectors})")
        pending = []

    for title in _iter_titles(limit, only, sleep, w):
        try:
            fetched = mediawiki.fetch_page_html(title, sleep=sleep, wiki=w)
            if not fetched:
                skipped += 1
                continue
            canonical, url, html = fetched
            text = clean.extract_text(html)
            if not text:
                skipped += 1
                continue
            chunks = chunk(text, title=canonical)
        except Exception as e:  # noqa: BLE001
            errors += 1
            print(f"[erro] {title}: {e}")
            continue

        if not chunks:
            skipped += 1
            continue

        pages += 1
        total_chunks += len(chunks)
        for c in chunks:
            word_hist[_word_count(c) // 25 * 25] += 1
        print(f"[{pages}] {canonical} — {len(chunks)} chunks")

        if dry_run:
            (out_path / f"{_slug(canonical)}.json").write_text(
                json.dumps(
                    {"title": canonical, "url": url, "chunks": chunks},
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            continue

        url_hash = _hash10(url)
        for i, c in enumerate(chunks, start=1):
            pending.append(
                {
                    "_id": f"{'wiki' if not is_mod else w.key}::{url_hash}::c{i}",
                    "_text": c,
                    "title": canonical,
                    "url": url,
                    "chunk_index": i,
                }
            )
        if len(pending) >= FLUSH_EVERY:
            flush_pending()

    flush_pending()

    summary = {
        "pages_ingested": pages,
        "pages_skipped": skipped,
        "pages_errored": errors,
        "chunks": total_chunks,
        "vectors_upserted": total_vectors,
        "vectors_failed": failed_vectors,
        "embedding_model": settings.EMBEDDING_MODEL,
        "chunk_words_histogram": dict(sorted(word_hist.items())),
        "elapsed_sec": round(time.time() - started, 1),
        "dry_run": dry_run,
        "wiki": w.key,
        "namespace": w.namespace,
    }
    if dry_run:
        (out_path / "_summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    print("\n=== resumo ===")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary
