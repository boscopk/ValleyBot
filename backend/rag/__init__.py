"""Camada de RAG: embeddings (API do Gemini) + recuperação no vetor DB."""
from backend.rag.embeddings import embed, embed_batch
from backend.rag.retrieval import retrieve

__all__ = ["embed", "embed_batch", "retrieve"]
