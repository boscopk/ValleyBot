"""Re-embeda uma base já indexada no Pinecone pra um índice novo, sem tocar na wiki.

Cada vetor guarda o texto do trecho no metadata (`text`, `title`, `url`...), então
dá pra gerar os vetores de novo com o modelo de embedding atual a partir do índice
antigo. Útil pra trocar de modelo/dimensão — e o único caminho hoje, já que a wiki
passou a bloquear acesso automatizado (Cloudflare) e `python -m backend.ingest`
não consegue mais baixar as páginas.

    python -m backend.ingest.reembed --source valleybot-index

O destino é o `PINECONE_INDEX_NAME` do .env, criado com a dimensão do
`EMBEDDING_PROVIDER` atual se não existir. O índice de origem só é lido, nunca
alterado.
"""
from __future__ import annotations

import argparse
import asyncio
import sys
import time

from backend.config import settings
from backend.db.pinecone_db import _client, ensure_index_exists
from backend.rag.embeddings import dimension, embed_batch

FETCH_BATCH = 100


def run(source: str) -> dict:
    try:  # títulos com acento; console cp1252 no Windows quebraria o print
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    target = settings.PINECONE_INDEX_NAME
    if source == target:
        raise SystemExit("Origem e destino são o mesmo índice — aponte PINECONE_INDEX_NAME pro índice novo.")

    started = time.time()
    src = _client().Index(source)
    total = src.describe_index_stats().total_vector_count
    dim = dimension()
    dst = ensure_index_exists(dimension=dim)
    print(
        f"{source} ({total} vetores) -> {target} "
        f"({settings.EMBEDDING_PROVIDER}: {settings.EMBEDDING_MODEL}, dim {dim})"
    )

    done = failed = skipped = 0
    for ids in src.list(limit=FETCH_BATCH):
        ids = list(ids)
        # Retomável: pula o que já está no destino (ex.: rodada anterior parou
        # no limite diário da API) — re-rodar não reprocessa nem gasta cota à toa.
        already = set(dst.fetch(ids=ids).vectors)
        skipped += len(already)
        todo = [i for i in ids if i not in already]
        if not todo:
            continue
        fetched = src.fetch(ids=todo).vectors
        items = [(vid, v.metadata) for vid, v in fetched.items() if (v.metadata or {}).get("text")]
        if not items:
            continue
        try:
            values = asyncio.run(embed_batch([md["text"] for _, md in items]))
            dst.upsert(vectors=[
                {"id": vid, "values": vec, "metadata": md}
                for (vid, md), vec in zip(items, values)
            ])
            done += len(items)
        except Exception as e:  # noqa: BLE001
            failed += len(items)
            print(f"  [erro] lote de {len(items)} falhou: {e}", flush=True)
            if "PerDay" in str(e):
                print("  Limite DIÁRIO da API atingido — parando. Rode de novo depois (retoma de onde parou).", flush=True)
                break
        print(f"  novos: {done} | já existiam: {skipped} | total origem: {total} (falhas: {failed})", flush=True)

    summary = {
        "source": source,
        "target": target,
        "vectors_reembedded": done,
        "vectors_skipped_existing": skipped,
        "vectors_failed": failed,
        "elapsed_sec": round(time.time() - started, 1),
    }
    print(summary)
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(prog="python -m backend.ingest.reembed", description=__doc__.splitlines()[0])
    ap.add_argument("--source", required=True, help="Índice de origem (só leitura).")
    run(ap.parse_args().source)


if __name__ == "__main__":
    main()
