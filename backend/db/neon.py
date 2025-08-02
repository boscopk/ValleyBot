import os
import asyncio
import asyncpg
from dotenv import load_dotenv
from datetime import datetime
import uuid
from typing import Optional, List, Dict, Any
import json

load_dotenv()

# Carregar configurações do Neon DB
NEON_DATABASE_URL = os.getenv("NEON_DATABASE_URL")

if not NEON_DATABASE_URL:
    raise ValueError("NEON_DATABASE_URL deve ser configurado no arquivo .env")

# Pool de conexões
_pool = None

async def get_pool():
    """Obtém o pool de conexões do banco de dados"""
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(NEON_DATABASE_URL)
    return _pool

async def close_pool():
    """Fecha o pool de conexões"""
    global _pool
    if _pool:
        await _pool.close()
        _pool = None

# Funções de usuário
async def create_user(email: str, username: str, password_hash: str, is_active: bool = True, is_admin: bool = False):
    """Cria um novo usuário no Neon DB"""
    try:
        pool = await get_pool()
        user_id = str(uuid.uuid4())
        now = datetime.utcnow()
        
        async with pool.acquire() as conn:
            query = """
                INSERT INTO users (id, email, username, password_hash, is_active, is_admin, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                RETURNING *
            """
            result = await conn.fetchrow(
                query, user_id, email, username, password_hash, is_active, is_admin, now, now
            )
            return dict(result) if result else None
    except Exception as e:
        print(f"Erro ao criar usuário: {e}")
        raise

async def create_oauth_user(email: str, username: str, provider: str, provider_user_id: str):
    """Cria um novo usuário OAuth no Neon DB"""
    try:
        pool = await get_pool()
        user_id = str(uuid.uuid4())
        now = datetime.utcnow()
        
        async with pool.acquire() as conn:
            query = """
                INSERT INTO users (id, email, username, provider, provider_user_id, is_active, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                RETURNING *
            """
            result = await conn.fetchrow(
                query, user_id, email, username, provider, provider_user_id, True, now, now
            )
            return dict(result) if result else None
    except Exception as e:
        print(f"Erro ao criar usuário OAuth: {e}")
        raise

async def get_user_by_email(email: str):
    """Busca um usuário pelo email"""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            query = "SELECT * FROM users WHERE email = $1"
            result = await conn.fetchrow(query, email)
            return dict(result) if result else None
    except Exception as e:
        print(f"Erro ao buscar usuário por email: {e}")
        return None

async def get_user_by_id(user_id: str):
    """Busca um usuário pelo ID"""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            query = "SELECT * FROM users WHERE id = $1"
            result = await conn.fetchrow(query, user_id)
            return dict(result) if result else None
    except Exception as e:
        print(f"Erro ao buscar usuário por ID: {e}")
        return None

async def update_user_profile(user_id: str, **kwargs):
    """Atualiza o perfil do usuário"""
    try:
        pool = await get_pool()
        
        # Construir query dinamicamente baseada nos campos fornecidos
        fields = []
        values = []
        param_count = 1
        
        for key, value in kwargs.items():
            if value is not None:
                fields.append(f"{key} = ${param_count}")
                values.append(value)
                param_count += 1
        
        if not fields:
            return None
            
        # Adicionar updated_at
        fields.append(f"updated_at = ${param_count}")
        values.append(datetime.utcnow())
        values.append(user_id)  # Para o WHERE
        
        query = f"""
            UPDATE users 
            SET {', '.join(fields)}
            WHERE id = ${param_count + 1}
            RETURNING *
        """
        
        async with pool.acquire() as conn:
            result = await conn.fetchrow(query, *values)
            return dict(result) if result else None
    except Exception as e:
        print(f"Erro ao atualizar perfil: {e}")
        return None

# Funções de chat
async def create_chat(user_id: str, title: str = "Nova Conversa"):
    """Cria um novo chat"""
    try:
        pool = await get_pool()
        chat_id = str(uuid.uuid4())
        now = datetime.utcnow()
        
        async with pool.acquire() as conn:
            query = """
                INSERT INTO chats (id, user_id, title, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5)
                RETURNING *
            """
            result = await conn.fetchrow(query, chat_id, user_id, title, now, now)
            return dict(result) if result else None
    except Exception as e:
        print(f"Erro ao criar chat: {e}")
        return None

async def get_user_chats(user_id: str):
    """Busca todos os chats de um usuário"""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            query = """
                SELECT c.*, 
                       (SELECT content FROM messages WHERE chat_id = c.id ORDER BY created_at DESC LIMIT 1) as last_message
                FROM chats c 
                WHERE c.user_id = $1 
                ORDER BY c.updated_at DESC
            """
            results = await conn.fetch(query, user_id)
            return [dict(row) for row in results]
    except Exception as e:
        print(f"Erro ao buscar chats: {e}")
        return []

async def update_chat(chat_id: str, title: str = None):
    """Atualiza um chat"""
    try:
        pool = await get_pool()
        
        fields = []
        values = []
        param_count = 1
        
        if title is not None:
            fields.append(f"title = ${param_count}")
            values.append(title)
            param_count += 1
            
        fields.append(f"updated_at = ${param_count}")
        values.append(datetime.utcnow())
        values.append(chat_id)
        
        query = f"""
            UPDATE chats 
            SET {', '.join(fields)}
            WHERE id = ${param_count + 1}
            RETURNING *
        """
        
        async with pool.acquire() as conn:
            result = await conn.fetchrow(query, *values)
            return dict(result) if result else None
    except Exception as e:
        print(f"Erro ao atualizar chat: {e}")
        return None

async def delete_chat(chat_id: str):
    """Deleta um chat e suas mensagens"""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            async with conn.transaction():
                # Deletar mensagens primeiro
                await conn.execute("DELETE FROM messages WHERE chat_id = $1", chat_id)
                # Deletar chat
                result = await conn.execute("DELETE FROM chats WHERE id = $1", chat_id)
                return result == "DELETE 1"
    except Exception as e:
        print(f"Erro ao deletar chat: {e}")
        return False

# Funções de mensagem
async def create_message(chat_id: str, user_id: str, role: str, content: str):
    """Cria uma nova mensagem"""
    try:
        pool = await get_pool()
        message_id = str(uuid.uuid4())
        now = datetime.utcnow()
        
        async with pool.acquire() as conn:
            async with conn.transaction():
                # Criar mensagem
                query = """
                    INSERT INTO messages (id, chat_id, user_id, role, content, created_at)
                    VALUES ($1, $2, $3, $4, $5, $6)
                    RETURNING *
                """
                result = await conn.fetchrow(query, message_id, chat_id, user_id, role, content, now)
                
                # Atualizar timestamp do chat
                await conn.execute(
                    "UPDATE chats SET updated_at = $1 WHERE id = $2",
                    now, chat_id
                )
                
                return dict(result) if result else None
    except Exception as e:
        print(f"Erro ao criar mensagem: {e}")
        return None

async def get_chat_messages(chat_id: str):
    """Busca todas as mensagens de um chat"""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            query = """
                SELECT * FROM messages 
                WHERE chat_id = $1 
                ORDER BY created_at ASC
            """
            results = await conn.fetch(query, chat_id)
            return [dict(row) for row in results]
    except Exception as e:
        print(f"Erro ao buscar mensagens: {e}")
        return []

# Funções de log e estatísticas
async def create_user_log(user_id: str, action: str, details: Dict[str, Any] = None):
    """Cria um log de ação do usuário"""
    try:
        pool = await get_pool()
        log_id = str(uuid.uuid4())
        now = datetime.utcnow()
        
        async with pool.acquire() as conn:
            query = """
                INSERT INTO user_logs (id, user_id, action, details, created_at)
                VALUES ($1, $2, $3, $4, $5)
                RETURNING *
            """
            result = await conn.fetchrow(
                query, log_id, user_id, action, json.dumps(details) if details else None, now
            )
            return dict(result) if result else None
    except Exception as e:
        print(f"Erro ao criar log: {e}")
        return None

async def update_user_stats(user_id: str, increment_messages: int = 0, increment_sessions: int = 0, topic: str = None):
    """Atualiza as estatísticas do usuário"""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            async with conn.transaction():
                # Verificar se já existe registro
                existing = await conn.fetchrow(
                    "SELECT * FROM user_stats WHERE user_id = $1", user_id
                )
                
                if existing:
                    # Atualizar existente
                    favorite_topics = json.loads(existing['favorite_topics']) if existing['favorite_topics'] else {}
                    if topic:
                        favorite_topics[topic] = favorite_topics.get(topic, 0) + 1
                    
                    query = """
                        UPDATE user_stats 
                        SET total_messages = total_messages + $1,
                            total_sessions = total_sessions + $2,
                            favorite_topics = $3,
                            last_active = $4
                        WHERE user_id = $5
                        RETURNING *
                    """
                    result = await conn.fetchrow(
                        query, increment_messages, increment_sessions, 
                        json.dumps(favorite_topics), datetime.utcnow(), user_id
                    )
                else:
                    # Criar novo
                    favorite_topics = {topic: 1} if topic else {}
                    query = """
                        INSERT INTO user_stats (user_id, total_messages, total_sessions, favorite_topics, last_active)
                        VALUES ($1, $2, $3, $4, $5)
                        RETURNING *
                    """
                    result = await conn.fetchrow(
                        query, user_id, increment_messages, increment_sessions,
                        json.dumps(favorite_topics), datetime.utcnow()
                    )
                
                return dict(result) if result else None
    except Exception as e:
        print(f"Erro ao atualizar estatísticas: {e}")
        return None

# Funções de administração
async def get_all_users(skip: int = 0, limit: int = 100):
    """Busca todos os usuários do sistema"""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            query = """
                SELECT * FROM users 
                ORDER BY created_at DESC 
                LIMIT $1 OFFSET $2
            """
            results = await conn.fetch(query, limit, skip)
            return [dict(row) for row in results]
    except Exception as e:
        print(f"Erro ao buscar usuários: {e}")
        return []

async def get_system_stats():
    """Obtém estatísticas gerais do sistema"""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Total de usuários
            total_users = await conn.fetchval("SELECT COUNT(*) FROM users")
            
            # Total de chats
            total_chats = await conn.fetchval("SELECT COUNT(*) FROM chats")
            
            # Total de mensagens
            total_messages = await conn.fetchval("SELECT COUNT(*) FROM messages")
            
            # Total de doações (se existir tabela)
            try:
                total_donations = await conn.fetchval("SELECT COALESCE(SUM(amount), 0) FROM donations")
            except:
                total_donations = 0
            
            return {
                "total_users": total_users or 0,
                "total_chats": total_chats or 0,
                "total_messages": total_messages or 0,
                "total_donations": total_donations or 0
            }
    except Exception as e:
        print(f"Erro ao buscar estatísticas: {e}")
        return {
            "total_users": 0,
            "total_chats": 0,
            "total_messages": 0,
            "total_donations": 0
        }

# Funções de feedback e doações
async def create_feedback(user_id: str, content: str, feedback_type: str = "general"):
    """Cria um feedback"""
    try:
        pool = await get_pool()
        feedback_id = str(uuid.uuid4())
        now = datetime.utcnow()
        
        async with pool.acquire() as conn:
            query = """
                INSERT INTO feedback (id, user_id, content, type, status, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
                RETURNING *
            """
            result = await conn.fetchrow(
                query, feedback_id, user_id, content, feedback_type, "pending", now, now
            )
            return dict(result) if result else None
    except Exception as e:
        print(f"Erro ao criar feedback: {e}")
        return None

async def create_donation(user_id: str, amount: float, currency: str = "BRL", payment_method: str = "pix"):
    """Cria uma doação"""
    try:
        pool = await get_pool()
        donation_id = str(uuid.uuid4())
        now = datetime.utcnow()
        
        async with pool.acquire() as conn:
            query = """
                INSERT INTO donations (id, user_id, amount, currency, status, payment_method, created_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
                RETURNING *
            """
            result = await conn.fetchrow(
                query, donation_id, user_id, amount, currency, "pending", payment_method, now
            )
            return dict(result) if result else None
    except Exception as e:
        print(f"Erro ao criar doação: {e}")
        return None

# Função para inicializar o banco de dados
async def init_database():
    """Inicializa o banco de dados com as tabelas necessárias"""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Criar tabelas se não existirem
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id UUID PRIMARY KEY,
                    email VARCHAR(255) UNIQUE NOT NULL,
                    username VARCHAR(100) NOT NULL,
                    password_hash VARCHAR(255),
                    is_active BOOLEAN DEFAULT TRUE,
                    is_admin BOOLEAN DEFAULT FALSE,
                    provider VARCHAR(50),
                    provider_user_id VARCHAR(255),
                    avatar_url TEXT,
                    bio TEXT,
                    last_login TIMESTAMP,
                    created_at TIMESTAMP DEFAULT NOW(),
                    updated_at TIMESTAMP DEFAULT NOW()
                );
            """)
            
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS chats (
                    id UUID PRIMARY KEY,
                    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
                    title VARCHAR(255) NOT NULL,
                    created_at TIMESTAMP DEFAULT NOW(),
                    updated_at TIMESTAMP DEFAULT NOW()
                );
            """)
            
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id UUID PRIMARY KEY,
                    chat_id UUID REFERENCES chats(id) ON DELETE CASCADE,
                    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
                    role VARCHAR(20) NOT NULL,
                    content TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT NOW()
                );
            """)
            
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS user_logs (
                    id UUID PRIMARY KEY,
                    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
                    action VARCHAR(100) NOT NULL,
                    details JSONB,
                    created_at TIMESTAMP DEFAULT NOW()
                );
            """)
            
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS user_stats (
                    user_id UUID PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                    total_messages INTEGER DEFAULT 0,
                    total_sessions INTEGER DEFAULT 0,
                    favorite_topics JSONB DEFAULT '{}',
                    last_active TIMESTAMP DEFAULT NOW()
                );
            """)
            
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS feedback (
                    id UUID PRIMARY KEY,
                    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
                    content TEXT NOT NULL,
                    type VARCHAR(50) DEFAULT 'general',
                    status VARCHAR(50) DEFAULT 'pending',
                    created_at TIMESTAMP DEFAULT NOW(),
                    updated_at TIMESTAMP DEFAULT NOW()
                );
            """)
            
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS donations (
                    id UUID PRIMARY KEY,
                    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
                    amount DECIMAL(10,2) NOT NULL,
                    currency VARCHAR(3) DEFAULT 'BRL',
                    status VARCHAR(50) DEFAULT 'pending',
                    payment_method VARCHAR(50),
                    created_at TIMESTAMP DEFAULT NOW()
                );
            """)
            
            # Criar índices para melhor performance
            await conn.execute("CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);")
            await conn.execute("CREATE INDEX IF NOT EXISTS idx_chats_user_id ON chats(user_id);")
            await conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_chat_id ON messages(chat_id);")
            await conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_user_id ON messages(user_id);")
            await conn.execute("CREATE INDEX IF NOT EXISTS idx_user_logs_user_id ON user_logs(user_id);")
            
            print("Banco de dados inicializado com sucesso!")
            
    except Exception as e:
        print(f"Erro ao inicializar banco de dados: {e}")
        raise
