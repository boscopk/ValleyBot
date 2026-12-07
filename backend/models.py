"""Modelos Pydantic da API.

Autenticação (signup/login/OAuth) é do Supabase Auth no front — por isso não há
modelos de credencial/token aqui. Estes modelos descrevem só o que entra e sai
dos endpoints já autenticados + o chat público.
"""
from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from fastapi import UploadFile as FastAPIUploadFile

from backend.mods import ModKey
from pydantic import BaseModel, ConfigDict, EmailStr, Field, HttpUrl, field_validator, model_validator

# --------------------------------------------------------------------------- #
# Usuário / perfil
# --------------------------------------------------------------------------- #
class UserBase(BaseModel):
    email: EmailStr
    username: str


class UserProfile(UserBase):
    id: str
    created_at: datetime
    avatar_url: Optional[HttpUrl] = None
    bio: Optional[str] = None
    is_admin: bool = False
    provider: Optional[str] = None
    last_login: Optional[datetime] = None
    total_messages: int = 0
    total_sessions: int = 0

    model_config = ConfigDict(from_attributes=True)


def _allowed_avatar_hosts() -> tuple[str, ...]:
    from urllib.parse import urlparse

    from backend.config import settings

    supa = urlparse(settings.SUPABASE_URL or "").hostname
    return tuple(h for h in (supa, "googleusercontent.com") if h)


class UserProfileUpdate(BaseModel):
    """Mesmos limites do front (Profile.tsx) — sem isso dava pra mandar 1 MB de
    bio direto pela API. `avatar_url` só aceita https do nosso Storage ou da
    foto do Google: qualquer outra URL viraria um "pixel" que vaza o IP de quem
    vê o perfil (inclusive o admin)."""

    username: Optional[str] = Field(None, min_length=3, max_length=20)
    avatar_url: Optional[HttpUrl] = None
    bio: Optional[str] = Field(None, max_length=280)

    @field_validator("username", "bio", mode="before")
    @classmethod
    def _strip(cls, v):
        return v.strip() if isinstance(v, str) else v

    @field_validator("avatar_url")
    @classmethod
    def _trusted_avatar_host(cls, v):
        if v is None:
            return v
        host = (v.host or "").lower()
        ok = v.scheme == "https" and any(
            host == h or host.endswith("." + h) for h in _allowed_avatar_hosts()
        )
        if not ok:
            raise ValueError("avatar_url precisa ser do Storage do ValleyBot ou do Google")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {"username": "abby_fan", "bio": "Fazendeiro de primeira viagem."}
        }
    )


class MeResponse(BaseModel):
    """Retorno de `GET /auth/me` — claims do Supabase + perfil da app."""

    id: str
    email: Optional[EmailStr] = None
    username: Optional[str] = None
    avatar_url: Optional[str] = None
    bio: Optional[str] = None
    is_admin: bool = False
    is_active: bool = True
    created_at: Optional[datetime] = None


class AvatarResponse(BaseModel):
    avatar_url: str


# --------------------------------------------------------------------------- #
# Chat
# --------------------------------------------------------------------------- #
class Message(BaseModel):
    id: str
    chat_id: str
    user_id: str
    role: str  # "user" | "assistant"
    content: str
    timestamp: datetime
    client_id: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class ChatHistory(BaseModel):
    id: str
    user_id: str
    title: str
    season: str
    day: int
    last_message: str
    created_at: datetime
    updated_at: datetime
    mods: list[str] = Field(
        default_factory=list,
        description="Mods marcados nesta conversa (ex.: [\"sve\"]). Vazio = jogo base.",
    )

    @field_validator("mods", mode="before")
    @classmethod
    def _null_mods(cls, v):
        return v or []

    model_config = ConfigDict(from_attributes=True)


# Limites por mensagem do histórico de visitante / importação.
USER_TURN_MAX_CHARS = 2000
ASSISTANT_TURN_MAX_CHARS = 6000


class ChatTurn(BaseModel):
    """Uma mensagem do histórico de visitante. Validado estritamente (role/tamanho/
    quantidade) porque esse campo é texto livre do cliente que vai direto pro
    prompt do LLM — sem schema, dava pra injetar falas falsas de 'ValleyBot'
    tentando mudar a persona ou as regras do sistema (prompt injection)."""

    role: Literal["user", "assistant"]
    # Teto geral = o da resposta do bot; a pergunta continua com 2000 (abaixo).
    content: str = Field(..., min_length=1, max_length=ASSISTANT_TURN_MAX_CHARS)

    @model_validator(mode="after")
    def _limit_by_role(self):
        # A resposta do bot passa de 2000 com frequência (até 900 tokens ≈
        # 3500 caracteres + linha de fontes) e volta inteira no histórico do
        # visitante / na importação. Com 2000 pra tudo, a pergunta SEGUINTE a
        # uma resposta longa era recusada (422) e a importação falhava.
        if self.role == "user" and len(self.content) > USER_TURN_MAX_CHARS:
            raise ValueError(
                f"Pergunta do histórico pode ter no máximo {USER_TURN_MAX_CHARS} caracteres"
            )
        return self


class ChatEditRequest(BaseModel):
    chat_id: str = Field(..., description="Conversa da pergunta editada.")
    message: str = Field(..., min_length=1, max_length=2000, description="Texto novo da pergunta.")
    client_id: UUID = Field(
        ...,
        description="Id novo (gerado pelo front) da pergunta editada — reenviar com o "
        "mesmo id devolve a resposta já salva, sem refazer a edição.",
    )
    message_id: Optional[str] = Field(
        None, description="Id no banco da pergunta que está sendo editada."
    )
    target_client_id: Optional[UUID] = Field(
        None,
        description="Alternativa a `message_id`: o `client_id` com que a pergunta "
        "foi enviada (o front ainda não sabe o id do banco das mensagens desta sessão).",
    )

    mods: Optional[list[ModKey]] = Field(
        None,
        max_length=2,
        description="Mods instalados no jogo do usuário (`sve`, `rsv`). A busca inclui "
        "a wiki de cada um. Omitido = mantém os da conversa.",
    )

    @model_validator(mode="after")
    def _one_target(self):
        if not self.message_id and not self.target_client_id:
            raise ValueError("Informe message_id ou target_client_id")
        return self


class ChatCancelRequest(BaseModel):
    client_id: UUID = Field(..., description="O mesmo `client_id` enviado no `/chat/send`.")


class ChatSendRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000, description="Mensagem do usuário.")
    chat_id: Optional[str] = Field(
        None, description="Só para usuário logado: continua um chat existente."
    )
    client_id: Optional[UUID] = Field(
        None,
        description=(
            "Id da mensagem gerado pelo front. Logado: reenviar com o mesmo id "
            "(queda de conexão, página recarregada) devolve a resposta já salva "
            "em vez de gerar e gravar de novo."
        ),
    )
    history: Optional[list[ChatTurn]] = Field(
        None,
        max_length=20,
        description=(
            "Só para visitante: contexto da conversa como lista de "
            "`{role, content}` (o backend não persiste nada de visitante)."
        ),
    )
    mods: Optional[list[ModKey]] = Field(
        None,
        max_length=2,
        description=(
            "Mods instalados no jogo do usuário: `sve` (Stardew Valley Expanded), "
            "`rsv` (Ridgeside Village). A busca inclui a wiki de cada um. Omitido "
            "numa conversa existente de usuário logado = mantém os mods salvos nela; "
            "`[]` = só jogo base."
        ),
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {"message": "Quais os melhores presentes pra Abigail?"}
        }
    )


class ChatImportRequest(BaseModel):
    """Conversa feita como visitante, importada ao criar conta/entrar. Mesmas
    regras do `history` de visitante por mensagem (role/tamanho), com até 40
    mensagens (20 trocas pergunta/resposta)."""

    import_id: UUID = Field(
        ...,
        description=(
            "Id da conversa gerado pelo front. Importar de novo com o mesmo id "
            "devolve o chat já criado em vez de duplicar."
        ),
    )
    messages: list[ChatTurn] = Field(..., min_length=2, max_length=40)


class ChatImportResponse(BaseModel):
    chat_id: str
    title: str


class ChatSendResponse(BaseModel):
    response: str
    chat_id: Optional[str] = None
    guest: bool
    suggest_mods: list[str] = Field(
        default_factory=list,
        description="Mods de que a pergunta parece tratar mas que não estão ligados "
        "nesta conversa. O front oferece ligar — o backend nunca liga sozinho.",
    )


class SuggestionsResponse(BaseModel):
    suggestions: list[str]

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "suggestions": [
                    "Qual o presente favorito do Sebastian?",
                    "Como maximizar o lucro no primeiro ano?",
                ]
            }
        }
    )


class ChatRenameRequest(BaseModel):
    """Renomeia e/ou troca os mods da conversa (pelo menos um dos dois)."""

    title: Optional[str] = Field(None, min_length=1, max_length=100)
    mods: Optional[list[ModKey]] = Field(
        None,
        max_length=2,
        description="Mods marcados em \"Meu jogo\" pra esta conversa (`sve`, `rsv`); `[]` = jogo base.",
    )

    @model_validator(mode="after")
    def _something(self):
        if self.title is None and self.mods is None:
            raise ValueError("Informe title e/ou mods")
        return self

    model_config = ConfigDict(json_schema_extra={"example": {"title": "Dicas de pesca"}})


# --------------------------------------------------------------------------- #
# Feedback / doações
# --------------------------------------------------------------------------- #
class Feedback(BaseModel):
    id: Optional[str] = None
    user_id: Optional[str] = None
    content: str
    type: str = Field(..., description="'bug' | 'feature' | 'general'")
    title: Optional[str] = None
    status: str = "pending"  # 'pending' | 'in_progress' | 'resolved'
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "type": "bug",
                "title": "Resposta cortada",
                "content": "A resposta parou no meio quando perguntei sobre pesca.",
            }
        },
    )


class FeedbackCreate(BaseModel):
    """Corpo de POST /feedback (visitante ou logado) — validado aqui, não só no front."""
    type: Literal["bug", "feature", "general"] = "general"
    title: Optional[str] = Field(None, max_length=80)
    content: str = Field(..., min_length=10, max_length=1000)

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "type": "bug",
                "title": "Resposta cortada",
                "content": "A resposta parou no meio quando perguntei sobre pesca.",
            }
        }
    )


class Donation(BaseModel):
    """Linha da tabela `donations` (listagem do admin)."""
    id: Optional[str] = None
    user_id: Optional[str] = None
    type_id: Optional[str] = None
    amount: float = Field(..., gt=0)
    currency: str = "BRL"
    status: str = "pending"  # 'pending' | 'completed' | 'failed' | 'refunded'
    payment_method: str
    mp_order_id: Optional[str] = None
    expires_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class DonationPixRequest(BaseModel):
    amount: float = Field(..., gt=0, description="Valor em reais")
    email: Optional[EmailStr] = Field(
        None,
        description="E-mail do pagador, exigido pelo Mercado Pago no Pix. Obrigatório "
        "pra visitante; logado usa o e-mail da conta. Não é armazenado.",
    )

    model_config = ConfigDict(
        json_schema_extra={"example": {"amount": 10.0, "email": "fazendeiro@example.com"}}
    )


class DonationPixResponse(BaseModel):
    donation_id: str
    status: str
    amount: float
    qr_code: str = Field(..., description="Pix copia-e-cola")
    qr_code_base64: Optional[str] = Field(None, description="PNG do QR code em base64")
    ticket_url: Optional[str] = None
    expires_at: Optional[datetime] = None


class DonationStatusResponse(BaseModel):
    donation_id: str
    status: str = Field(..., description="'pending' | 'completed' | 'failed' | 'refunded'")
    amount: float


# --------------------------------------------------------------------------- #
# Admin / infra
# --------------------------------------------------------------------------- #
class UsageDay(BaseModel):
    date: str = Field(..., description="Dia (horário de Brasília), YYYY-MM-DD")
    guest_questions: int
    user_questions: int
    new_users: int
    donations_paid: int
    donations_amount: float


class UsageTotals(BaseModel):
    guest_questions: int
    user_questions: int
    new_users: int
    donations_paid: int
    donations_amount: float


class UsageMetrics(BaseModel):
    days: int
    series: list[UsageDay]
    totals: UsageTotals


class AIHealthMetrics(BaseModel):
    days: int
    total_questions: int
    by_provider: dict[str, int] = Field(..., description="Quem respondeu de fato, ex. {groq: 120, gemini: 3}")
    fallback_count: int
    fallback_rate: float
    error_count: int
    error_rate: float
    latency_avg_ms: Optional[int] = None
    latency_p95_ms: Optional[int] = None
    low_context_count: int
    low_context_rate: float
    rate_limited: dict[str, int] = Field(..., description="Bloqueios por escopo: guest_chat, auth_chat, donation")


class DonationMonth(BaseModel):
    month: str
    paid: int
    amount: float


class DonationMetrics(BaseModel):
    generated: int
    paid: int
    conversion_rate: float
    paid_amount: float
    avg_ticket: float
    guest_paid: int
    user_paid: int
    by_status: dict[str, int]
    by_month: list[DonationMonth]


class KnowledgeGap(BaseModel):
    created_at: Optional[str] = None
    question: str
    rag_top_score: Optional[float] = None
    rag_top_title: Optional[str] = None
    is_guest: bool
    kind: Literal["gap", "conversa", "fora"] = "gap"
    # False: evento de antes da classificação (pode ser continuação de conversa)
    classified: bool = True
    search_query: Optional[str] = None


class SystemStats(BaseModel):
    total_users: int = 0
    total_chats: int = 0
    total_messages: int = 0


class FeedbackUpdateResponse(BaseModel):
    status: str
    feedback_id: str


class HealthResponse(BaseModel):
    status: str


class RootResponse(BaseModel):
    message: str
    version: str
    docs: str


# Alias usado nas rotas de upload.
UploadFile = FastAPIUploadFile
