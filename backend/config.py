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


_DEFAULT_EMBEDDING_MODEL = {
    "pinecone": "llama-text-embed-v2",
    "gemini": "gemini-embedding-001",
    "local": "paraphrase-multilingual-MiniLM-L12-v2",
}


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
    # Só pra chave de API que não é de um workspace específico (a API exige o header).
    ANTHROPIC_WORKSPACE_ID: str = os.getenv("ANTHROPIC_WORKSPACE_ID", "").strip()
    # Groq: free tier (Llama) usado como fallback quando o provider principal falha
    # (ex.: 503 de alta demanda do Gemini free tier). Vazio = sem fallback.
    GROQ_API_KEY: str | None = os.getenv("GROQ_API_KEY")
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "").strip()
    LLM_FALLBACK_PROVIDER: str = os.getenv("LLM_FALLBACK_PROVIDER", "groq").strip().lower()
    # Tempo máximo de cada provedor antes de desistir dele (e cair no fallback).
    # Sem isso os SDKs esperam até minutos (timeout padrão + retries internos) e
    # o usuário ficava vendo "pensando..." sem fim.
    LLM_TIMEOUT_SECONDS: float = float(os.getenv("LLM_TIMEOUT_SECONDS", "25"))
    # Perguntas amplas (busca em partes) usam raciocínio "medium": mais lento.
    LLM_REASONING_TIMEOUT_SECONDS: float = float(os.getenv("LLM_REASONING_TIMEOUT_SECONDS", "50"))

    # --- RAG ---
    # pinecone (padrão): modelo hospedado pelo Pinecone, processo leve, 5M
    # tokens/mês grátis. gemini: API, processo leve, free tier de 1.000/dia.
    # local: sentence-transformers/PyTorch no processo (~700MB de RAM), exige
    # requirements-local.txt. Ver backend/rag/embeddings.py. Cada provedor/modelo
    # precisa do seu próprio índice no Pinecone: vetores de modelos diferentes
    # não são comparáveis entre si.
    EMBEDDING_PROVIDER: str = os.getenv("EMBEDDING_PROVIDER", "pinecone").strip().lower()
    EMBEDDING_MODEL: str = (
        os.getenv("EMBEDDING_MODEL", "").strip()
        or _DEFAULT_EMBEDDING_MODEL.get(EMBEDDING_PROVIDER, "llama-text-embed-v2")
    )
    # Vale pra pinecone e gemini (local usa a dimensão nativa do modelo, 384).
    # 768 é um bom meio-termo de qualidade x espaço/busca no índice.
    EMBEDDING_DIMENSIONS: int = int(os.getenv("EMBEDDING_DIMENSIONS", "768"))
    RAG_TOP_K: int = int(os.getenv("RAG_TOP_K", "5"))
    # Abaixo desse score (melhor trecho), a pergunta conta como "lacuna da base"
    # no painel admin, e só páginas a partir dele viram "Fonte:" na resposta.
    # Calibrado pro llama-text-embed-v2 com os dados reais (dez/2026): páginas
    # certas ficam ~0.36+; abaixo de ~0.33 costuma ser página errada.
    RAG_GAP_SCORE: float = float(os.getenv("RAG_GAP_SCORE", "0.35"))
    # Teto da chamada que entende a mensagem (reescrita + tipo) antes da busca.
    # Passou disso, segue com a mensagem original — nunca trava a resposta.
    UNDERSTAND_TIMEOUT_SECONDS: float = float(os.getenv("UNDERSTAND_TIMEOUT_SECONDS", "8"))
    # Grava eventos de uso (tabela usage_events) pro painel admin.
    USAGE_EVENTS_ENABLED: bool = _bool("USAGE_EVENTS_ENABLED", True)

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
    # Teto somando TODOS os visitantes (protege a cota diária da IA contra muitas
    # máquinas ao mesmo tempo). Passou: visitante recebe 429; logado segue.
    GUEST_GLOBAL_PER_MINUTE: int = int(os.getenv("GUEST_GLOBAL_PER_MINUTE", "30"))
    GUEST_GLOBAL_PER_HOUR: int = int(os.getenv("GUEST_GLOBAL_PER_HOUR", "600"))
    # Botão Parar (por usuário ou IP) e consulta de status do Pix (por IP).
    CANCEL_RATE_LIMIT: str = os.getenv("CANCEL_RATE_LIMIT", "60/minute")
    DONATION_STATUS_RATE_LIMIT: str = os.getenv("DONATION_STATUS_RATE_LIMIT", "60/minute")
    # De onde vem o IP do visitante (rate limit por IP). Vazio = IP da conexão,
    # que atrás de proxy (Render) é o do proxy e junta todo mundo num limite só.
    # "x-forwarded-for" usa a entrada a XFF_TRUSTED_HOPS posições da direita
    # (a ponta esquerda é forjável). Outro nome = valor do header, ex.
    # "cf-connecting-ip" (só é seguro se o proxy sobrescrever esse header).
    CLIENT_IP_HEADER: str = os.getenv("CLIENT_IP_HEADER", "").strip().lower()
    XFF_TRUSTED_HOPS: int = int(os.getenv("XFF_TRUSTED_HOPS", "1"))
    # Feedback (visitante por IP, logado por usuário) — o endpoint é aberto.
    FEEDBACK_RATE_LIMIT: str = os.getenv("FEEDBACK_RATE_LIMIT", "5/hour")
    # Criação de cobrança Pix, por IP (cada uma chama a API do Mercado Pago).
    DONATION_RATE_LIMIT: str = os.getenv("DONATION_RATE_LIMIT", "10/hour")
    # Importar conversa de visitante pra conta (por usuário).
    CHAT_IMPORT_RATE_LIMIT: str = os.getenv("CHAT_IMPORT_RATE_LIMIT", "10/hour")
    # Troca de foto de perfil (por usuário).
    AVATAR_RATE_LIMIT: str = os.getenv("AVATAR_RATE_LIMIT", "10/hour")

    # --- Doações (Mercado Pago, Pix) ---
    MERCADOPAGO_ACCESS_TOKEN: str | None = os.getenv("MERCADOPAGO_ACCESS_TOKEN")
    # "Assinatura secreta" do webhook (painel do MP → Suas integrações → Webhooks).
    MERCADOPAGO_WEBHOOK_SECRET: str | None = os.getenv("MERCADOPAGO_WEBHOOK_SECRET")
    DONATION_MIN_AMOUNT: float = float(os.getenv("DONATION_MIN_AMOUNT", "1"))
    DONATION_MAX_AMOUNT: float = float(os.getenv("DONATION_MAX_AMOUNT", "1000"))
    # Mínimo aceito pelo MP é 30.
    DONATION_PIX_EXPIRATION_MINUTES: int = int(os.getenv("DONATION_PIX_EXPIRATION_MINUTES", "30"))

    # --- Mod parqueado ---
    MOD_API_TOKEN: str | None = os.getenv("MOD_API_TOKEN")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
