"""Ingestão da base de conhecimento: wiki PT -> Pinecone.

Rebuild limpo — enumera todas as páginas da wiki pela MediaWiki API, faz wipe
total do índice e reconstrói. Rode com `python -m backend.ingest` (veja
`python -m backend.ingest --help`).

O import deste pacote é leve: nada de rede, modelo de embedding ou NLTK acontece
até `run()` ser chamado.
"""
from __future__ import annotations

from backend.ingest.runner import run

__all__ = ["run", "main"]


def main() -> None:
    from backend.ingest.__main__ import main as _main

    _main()
