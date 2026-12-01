"""Modelos Pydantic da API.

Autenticação (signup/login/OAuth) é do Supabase Auth no front — por isso não há
modelos de credencial/token aqui. Estes modelos descrevem só o que entra e sai
dos endpoints já autenticados + o chat público.
"""
from datetime import datetime
from typing import Literal, Optional

from fastapi import UploadFile as FastAPIUploadFile
from pydantic import BaseModel, ConfigDict, EmailStr, Field, HttpUrl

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


class UserProfileUpdate(BaseModel):
    username: Optional[str] = None
    avatar_url: Optional[HttpUrl] = None
    bio: Optional[str] = None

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

    model_config = ConfigDict(from_attributes=True)


class ChatTurn(BaseModel):
    """Uma mensagem do histórico de visitante. Validado estritamente (role/tamanho/
    quantidade) porque esse campo é texto livre do cliente que vai direto pro
    prompt do LLM — sem schema, dava pra injetar falas falsas de 'ValleyBot'
    tentando mudar a persona ou as regras do sistema (prompt injection)."""

    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=2000)


class ChatSendRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000, description="Mensagem do usuário.")
    chat_id: Optional[str] = Field(
        None, description="Só para usuário logado: continua um chat existente."
    )
    history: Optional[list[ChatTurn]] = Field(
        None,
        max_length=20,
        description=(
            "Só para visitante: contexto da conversa como lista de "
            "`{role, content}` (o backend não persiste nada de visitante)."
        ),
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {"message": "Quais os melhores presentes pra Abigail?"}
        }
    )


class ChatSendResponse(BaseModel):
    response: str
    chat_id: Optional[str] = None
    guest: bool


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
    title: str = Field(..., min_length=1, max_length=100)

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


class Donation(BaseModel):
    id: Optional[str] = None
    user_id: Optional[str] = None
    type_id: Optional[str] = None
    amount: float = Field(..., gt=0)
    currency: str = "BRL"
    status: str = "pending"  # 'pending' | 'completed' | 'failed'
    payment_method: str
    created_at: Optional[datetime] = None

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {"amount": 15.0, "payment_method": "pix"}
        },
    )


# --------------------------------------------------------------------------- #
# Admin / infra
# --------------------------------------------------------------------------- #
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
