from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, HttpUrl
from typing import List, Optional, Dict, Any
import uuid
from fastapi import UploadFile as FastAPIUploadFile

# Modelos para autenticação e usuários
class UserBase(BaseModel):
    email: EmailStr
    username: str
    
class UserCreate(UserBase):
    password: str
    
class UserLogin(BaseModel):
    email: EmailStr
    password: str
    
class UserOAuth(UserBase):
    provider: str
    provider_user_id: str
    avatar_url: Optional[HttpUrl] = None
    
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
    
    class Config:
        from_attributes = True
        
class UserProfileUpdate(BaseModel):
    username: Optional[str] = None
    avatar_url: Optional[HttpUrl] = None
    bio: Optional[str] = None
    
class UserDB(UserBase):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    is_active: bool = True
    is_admin: bool = False
    provider: Optional[str] = None
    provider_user_id: Optional[str] = None
    avatar_url: Optional[HttpUrl] = None
    bio: Optional[str] = None
    last_login: Optional[datetime] = None
    
    class Config:
        from_attributes = True

# Modelos para mensagens e histórico de chat
class Message(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    chat_id: str
    user_id: str
    role: str  # "user" ou "assistant"
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        from_attributes = True

class ChatHistory(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    title: str
    season: str
    day: int
    last_message: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        from_attributes = True

# Modelos para tokens e autenticação
class Token(BaseModel):
    access_token: str
    token_type: str
    
class TokenData(BaseModel):
    user_id: Optional[str] = None
    
# Modelos para vetores e embeddings
class EmbeddingVector(BaseModel):
    id: str
    content: str
    embedding: List[float]
    metadata: Dict[str, Any]
    
# Modelos para logs e estatísticas
class UserLog(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    action: str
    details: Optional[Dict[str, Any]] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        from_attributes = True

class UserStats(BaseModel):
    user_id: str
    total_messages: int = 0
    total_sessions: int = 0
    favorite_topics: Dict[str, int] = {}
    last_active: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        from_attributes = True

# Modelos para feedback e doações
class Feedback(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    content: str
    type: str  # 'bug', 'feature', 'general'
    status: str = 'pending'  # 'pending', 'in_progress', 'resolved'
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        from_attributes = True

class Donation(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    amount: float
    currency: str = 'BRL'
    status: str  # 'pending', 'completed', 'failed'
    payment_method: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        from_attributes = True

# Alias para UploadFile do FastAPI
UploadFile = FastAPIUploadFile

# Modelos específicos para a API

class ChatRequest(BaseModel):
    """Modelo para requisições de chat"""
    message: str = Field(
        ..., 
        description="Mensagem do usuário para o assistente",
        example="Como faço para plantar morangos no Stardew Valley?"
    )
    chat_id: Optional[str] = Field(
        None,
        description="ID do chat existente (opcional, será criado um novo se não fornecido)"
    )

class ChatResponse(BaseModel):
    """Modelo para respostas de chat"""
    response: str = Field(
        ...,
        description="Resposta do assistente",
        example="Para plantar morangos no Stardew Valley, você precisa..."
    )
    chat_id: str = Field(
        ...,
        description="ID do chat"
    )
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp da resposta"
    )

class HistoryResponse(BaseModel):
    """Modelo para resposta do histórico"""
    history: List[Dict[str, Any]] = Field(
        ...,
        description="Lista de conversas do histórico",
        example=[
            {
                "timestamp": "2024-01-01T12:00:00Z",
                "user_message": "Como plantar morangos?",
                "assistant_message": "Para plantar morangos...",
                "user_id": "user123"
            }
        ]
    )

class SystemStatus(BaseModel):
    """Modelo para status do sistema"""
    status: str = Field(
        ...,
        description="Status geral do sistema",
        example="online"
    )
    embeddings: Dict[str, Any] = Field(
        ...,
        description="Estatísticas dos embeddings"
    )
    history: Dict[str, Any] = Field(
        ...,
        description="Estatísticas do histórico"
    )
    version: str = Field(
        ...,
        description="Versão da API",
        example="2.0.0"
    )

class EmbeddingsStats(BaseModel):
    """Modelo para estatísticas dos embeddings"""
    initialized: bool = Field(
        ...,
        description="Se o sistema de embeddings está inicializado"
    )
    total_chunks: Optional[int] = Field(
        None,
        description="Número total de chunks de conhecimento"
    )
    embedding_dimension: Optional[int] = Field(
        None,
        description="Dimensão dos vetores de embedding"
    )
    model_name: Optional[str] = Field(
        None,
        description="Nome do modelo de embeddings utilizado"
    )

class HistoryStats(BaseModel):
    """Modelo para estatísticas do histórico"""
    total_conversations: int = Field(
        ...,
        description="Número total de conversas armazenadas"
    )
    context_size: int = Field(
        ...,
        description="Tamanho atual do contexto em memória"
    )
    max_context_size: int = Field(
        ...,
        description="Tamanho máximo do contexto"
    )

class APIInfo(BaseModel):
    """Modelo para informações da API"""
    message: str = Field(
        ...,
        description="Mensagem de boas-vindas",
        example="ValleyBot API está funcionando!"
    )
    version: str = Field(
        ...,
        description="Versão da API",
        example="2.0.0"
    )
    docs: str = Field(
        ...,
        description="URL da documentação interativa",
        example="/docs"
    )
    redoc: str = Field(
        ...,
        description="URL da documentação alternativa",
        example="/redoc"
    )
    system_status: str = Field(
        ...,
        description="URL do status do sistema",
        example="/system/status"
    )
    description: str = Field(
        ...,
        description="Descrição da API",
        example="API para o assistente de Stardew Valley"
    )

class HealthCheck(BaseModel):
    """Modelo para verificação de saúde"""
    status: str = Field(
        ...,
        description="Status de saúde da API",
        example="ok"
    )
    message: str = Field(
        ...,
        description="Mensagem de status",
        example="API funcionando normalmente"
    )
    timestamp: str = Field(
        ...,
        description="Timestamp da verificação",
        example="2024-01-01T00:00:00Z"
    )
