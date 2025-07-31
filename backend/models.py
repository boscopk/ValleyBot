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
