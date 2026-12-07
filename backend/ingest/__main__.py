"""CLI da ingestão. `python -m backend.ingest [opções]`."""
from __future__ import annotations

import argparse

from backend.ingest.mediawiki import WIKIS
from backend.ingest.runner import DEFAULT_OUT, run


def main() -> None:
    ap = argparse.ArgumentParser(
        prog="python -m backend.ingest",
        description="Reconstrói a base de conhecimento (wiki PT ou wiki de mod) no Pinecone.",
    )
    ap.add_argument(
        "--wiki",
        choices=sorted(WIKIS),
        default="pt",
        help="Qual wiki ingerir: pt (oficial, índice inteiro) ou um mod — sve "
        "(Stardew Valley Expanded), rsv (Ridgeside Village) — que vai pro seu "
        "próprio namespace sem tocar no jogo base. Padrão: pt.",
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="Só baixa, limpa e chunka; grava em disco para revisão. Não toca no Pinecone.",
    )
    ap.add_argument(
        "--limit",
        type=int,
        default=None,
        metavar="N",
        help="Ingere no máximo N páginas (útil com --dry-run).",
    )
    ap.add_argument(
        "--only",
        nargs="+",
        metavar="TÍTULO",
        help="Processa só estes títulos da wiki (pula a enumeração). Ex.: "
        '--only Abigail Agricultura "Centro Comunitário". Ótimo com --dry-run.',
    )
    ap.add_argument(
        "--no-wipe",
        action="store_true",
        help="Não apaga o índice antes de reconstruir (upsert por cima).",
    )
    ap.add_argument(
        "--yes",
        action="store_true",
        help="Não pede confirmação para o wipe.",
    )
    ap.add_argument(
        "--out",
        default=str(DEFAULT_OUT),
        metavar="DIR",
        help=f"Diretório dos chunks no --dry-run (padrão: {DEFAULT_OUT}).",
    )
    ap.add_argument(
        "--sleep",
        type=float,
        default=0.6,
        metavar="SEG",
        help="Espera base entre requests à wiki (padrão: 0.6).",
    )
    args = ap.parse_args()

    run(
        dry_run=args.dry_run,
        limit=args.limit,
        only=args.only,
        no_wipe=args.no_wipe,
        assume_yes=args.yes,
        out_dir=args.out,
        sleep=args.sleep,
        wiki=args.wiki,
    )


if __name__ == "__main__":
    main()
