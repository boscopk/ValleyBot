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
    # Groq: free tier (Llama) usado como fallback quando o provider principal falha
    # (ex.: 503 de alta demanda do Gemini free tier). Vazio = sem fallback.
    GROQ_API_KEY: str | None = os.getenv("GROQ_API_KEY")
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "").strip()
    LLM_FALLBACK_PROVIDER: str = os.getenv("LLM_FALLBACK_PROVIDER", "groq").strip().lower()

    # --- RAG ---
    # Modelo multilíngue (bem melhor em PT que o all-MiniLM-L6-v2). Mesma dimensão
    # 384, então o índice Pinecone continua compatível — mas exige rebuild da base
    # (`python -m backend.ingest`): vetores gerados por modelos diferentes não são
    # comparáveis entre si.
    EMBEDDING_MODEL: str = os.getenv(
        "EMBEDDING_MODEL", "paraphrase-multilingual-MiniLM-L12-v2"
    ).strip()
    RAG_TOP_K: int = int(os.getenv("RAG_TOP_K", "5"))

    # --- Ingestão (backend.ingest) ---
    INGEST_CHUNK_WORDS: int = int(os.getenv("INGEST_CHUNK_WORDS", "220"))
    INGEST_CHUNK_OVERLAP: int = int(os.getenv("INGEST_CHUNK_OVERLAP", "40"))
    INGEST_USER_AGENT: str = os.getenv(
        "INGEST_USER_AGENT",
        "ValleyBot/1.0 (+https://github.com/boscopk/ValleyBot)",
    ).strip()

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

    # --- Rate limit ---
    GUEST_RATE_LIMIT: str = os.getenv("GUEST_RATE_LIMIT", "20/hour")
    # Visitante é limitado por IP; sem isso, usuário logado (conta grátis, trivial
    # de criar) tinha zero limite em /chat/send — fácil de abusar pra estourar
    # custo/cota das chaves de LLM. Chave aqui é o user_id (do JWT), não o IP.
    AUTH_RATE_LIMIT: str = os.getenv("AUTH_RATE_LIMIT", "60/hour")

    # --- Mod parqueado ---
    MOD_API_TOKEN: str | None = os.getenv("MOD_API_TOKEN")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
