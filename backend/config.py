"""Configuração central do backend, lida do ambiente (.env).

Importe daqui em vez de espalhar `os.getenv` pelo código.
"""
import os
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "t", "yes", "y")


def _list(name: str, default: str = "") -> list[str]:
    raw = os.getenv(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


class Settings:
    # --- App ---
    DEBUG: bool = _bool("DEBUG", False)
    CORS_ENABLED: bool = _bool("CORS_ENABLED", True)
    CORS_ORIGINS: list[str] = _list("CORS_ORIGINS", "http://localhost:3000")

    # --- LLM ---
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
    LLM_MODEL: str = os.getenv("LLM_MODEL", "").strip()
    GEMINI_API_KEY: str | None = os.getenv("GEMINI_API_KEY")
    OPENAI_API_KEY: str | None = os.getenv("OPENAI_API_KEY")
    ANTHROPIC_API_KEY: str | None = os.getenv("ANTHROPIC_API_KEY")

    # --- RAG ---
    # Mantido em all-MiniLM-L6-v2 até o rebuild do índice (Fase 3), quando passa a
    # paraphrase-multilingual-MiniLM-L12-v2. Ambos têm 384 dimensões.
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2").strip()
    RAG_TOP_K: int = int(os.getenv("RAG_TOP_K", "5"))

    # --- Vector DB ---
    PINECONE_API_KEY: str | None = os.getenv("PINECONE_API_KEY")
    PINECONE_ENVIRONMENT: str = os.getenv("PINECONE_ENVIRONMENT", "us-east-1")
    PINECONE_INDEX_NAME: str = os.getenv("PINECONE_INDEX_NAME", "valleybot-index")

    # --- Supabase ---
    SUPABASE_URL: str | None = os.getenv("SUPABASE_URL")
    SUPABASE_KEY: str | None = os.getenv("SUPABASE_KEY")
    SUPABASE_SERVICE_KEY: str | None = os.getenv("SUPABASE_SERVICE_KEY")
    # Segredo JWT do projeto Supabase (Dashboard → Settings → API → JWT Settings).
    SUPABASE_JWT_SECRET: str | None = os.getenv("SUPABASE_JWT_SECRET")

    # --- Rate limit (visitante) ---
    GUEST_RATE_LIMIT: str = os.getenv("GUEST_RATE_LIMIT", "20/hour")

    # --- Mod parqueado ---
    MOD_API_TOKEN: str | None = os.getenv("MOD_API_TOKEN")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
