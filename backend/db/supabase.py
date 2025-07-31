import os
from supabase import create_client, Client
from dotenv import load_dotenv
from datetime import datetime
import uuid
from typing import Optional
from fastapi import UploadFile

load_dotenv()

# Carregar configurações do Supabase
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("SUPABASE_URL e SUPABASE_KEY devem ser configurados no arquivo .env")

# Inicializar cliente Supabase
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# Funções de usuário
async def create_user(email: str, username: str, password_hash: str, is_active: bool = True, is_admin: bool = False):
    """Cria um novo usuário no Supabase"""
    try:
        # Gerar UUID para o usuário
        user_id = str(uuid.uuid4())
        now = datetime.utcnow().isoformat()
        
        response = supabase.table("users").insert({
            "id": user_id,
            "email": email,
            "username": username,
            "password_hash": password_hash,
            "is_active": is_active,
            "is_admin": is_admin,
            "created_at": now,
            "updated_at": now
        }).execute()
        
        if not response.data:
            raise Exception("Nenhum dado retornado após inserção")
            
        return response.data[0]
    except Exception as e:
        print(f"Erro ao criar usuário: {e}")
        raise

async def create_oauth_user(email, username, provider, provider_user_id):
    """Cria um novo usuário OAuth no Supabase"""
    try:
        response = supabase.table("users").insert({
            "email": email,
            "username": username,
            "provider": provider,
            "provider_user_id": provider_user_id,
            "is_active": True,
            "is_admin": False
        }).execute()
        return response.data[0] if response.data else None
    except Exception as e:
        print(f"Erro ao criar usuário OAuth: {e}")
        return None

async def get_user_by_email(email):
    """Busca um usuário pelo email"""
    try:
        response = supabase.table("users").select("*").eq("email", email).execute()
        return response.data[0] if response.data else None
    except Exception as e:
        print(f"Erro ao buscar usuário: {e}")
        return None

async def get_user_by_id(user_id):
    """Busca um usuário pelo ID"""
    try:
        response = supabase.table("users").select("*").eq("id", user_id).execute()
        return response.data[0] if response.data else None
    except Exception as e:
        print(f"Erro ao buscar usuário: {e}")
        return None

# Funções de chat
async def create_chat(user_id, title, season, day, last_message):
    """Cria um novo chat para o usuário"""
    try:
        response = supabase.table("chat_history").insert({
            "user_id": user_id,
            "title": title,
            "season": season,
            "day": day,
            "last_message": last_message
        }).execute()
        return response.data[0] if response.data else None
    except Exception as e:
        print(f"Erro ao criar chat: {e}")
        return None

async def get_user_chats(user_id):
    """Busca todos os chats de um usuário"""
    try:
        response = supabase.table("chat_history").select("*").eq("user_id", user_id).order("updated_at", desc=True).execute()
        return response.data
    except Exception as e:
        print(f"Erro ao buscar chats: {e}")
        return []

async def update_chat(chat_id, title=None, last_message=None):
    """Atualiza um chat existente"""
    try:
        update_data = {}
        if title:
            update_data["title"] = title
        if last_message:
            update_data["last_message"] = last_message
        
        update_data["updated_at"] = "now()"
        
        response = supabase.table("chat_history").update(update_data).eq("id", chat_id).execute()
        return response.data[0] if response.data else None
    except Exception as e:
        print(f"Erro ao atualizar chat: {e}")
        return None

async def delete_chat(chat_id):
    """Exclui um chat e suas mensagens"""
    try:
        # Primeiro exclui as mensagens
        supabase.table("messages").delete().eq("chat_id", chat_id).execute()
        # Depois exclui o chat
        response = supabase.table("chat_history").delete().eq("id", chat_id).execute()
        return True
    except Exception as e:
        print(f"Erro ao excluir chat: {e}")
        return False

# Funções de mensagem
async def create_message(chat_id, user_id, role, content):
    """Cria uma nova mensagem no chat"""
    try:
        response = supabase.table("messages").insert({
            "chat_id": chat_id,
            "user_id": user_id,
            "role": role,
            "content": content
        }).execute()
        return response.data[0] if response.data else None
    except Exception as e:
        print(f"Erro ao criar mensagem: {e}")
        return None

async def get_chat_messages(chat_id):
    """Busca todas as mensagens de um chat"""
    try:
        response = supabase.table("messages").select("*").eq("chat_id", chat_id).order("timestamp", desc=False).execute()
        return response.data
    except Exception as e:
        print(f"Erro ao buscar mensagens: {e}")
        return []

# Funções de log
async def create_user_log(user_id, action, details=None):
    """Cria um novo log de atividade do usuário"""
    try:
        response = supabase.table("user_logs").insert({
            "user_id": user_id,
            "action": action,
            "details": details
        }).execute()
        return response.data[0] if response.data else None
    except Exception as e:
        print(f"Erro ao criar log: {e}")
        return None

async def update_user_stats(user_id, increment_messages=0, increment_sessions=0, topic=None):
    """Atualiza as estatísticas do usuário"""
    try:
        # Verificar se já existe estatística para o usuário
        response = supabase.table("user_stats").select("*").eq("user_id", user_id).execute()
        
        if response.data:
            # Atualizar estatísticas existentes
            stats = response.data[0]
            total_messages = stats.get("total_messages", 0) + increment_messages
            total_sessions = stats.get("total_sessions", 0) + increment_sessions
            
            favorite_topics = stats.get("favorite_topics", {})
            if topic:
                favorite_topics[topic] = favorite_topics.get(topic, 0) + 1
            
            update_data = {
                "total_messages": total_messages,
                "total_sessions": total_sessions,
                "favorite_topics": favorite_topics,
                "last_active": "now()"
            }
            
            response = supabase.table("user_stats").update(update_data).eq("user_id", user_id).execute()
        else:
            # Criar novas estatísticas
            favorite_topics = {topic: 1} if topic else {}
            
            response = supabase.table("user_stats").insert({
                "user_id": user_id,
                "total_messages": increment_messages,
                "total_sessions": increment_sessions,
                "favorite_topics": favorite_topics
            }).execute()
            
        return response.data[0] if response.data else None
    except Exception as e:
        print(f"Erro ao atualizar estatísticas: {e}")
        return None

# Funções de administração
async def get_all_users(skip: int = 0, limit: int = 100):
    """Busca todos os usuários do sistema"""
    try:
        response = supabase.table("users").select("*").range(skip, skip + limit).execute()
        return response.data
    except Exception as e:
        print(f"Erro ao buscar usuários: {e}")
        return []

async def get_system_stats():
    """Obtém estatísticas gerais do sistema"""
    try:
        # Total de usuários
        users = await supabase.table("users").select("count").execute()
        total_users = users.count if users.count else 0
        
        # Total de chats
        chats = await supabase.table("chats").select("count").execute()
        total_chats = chats.count if chats.count else 0
        
        # Total de mensagens
        messages = await supabase.table("messages").select("count").execute()
        total_messages = messages.count if messages.count else 0
        
        # Total de doações
        donations = await supabase.table("donations").select("sum(amount)").execute()
        total_donations = donations.data[0]["sum"] if donations.data else 0
        
        return {
            "total_users": total_users,
            "total_chats": total_chats,
            "total_messages": total_messages,
            "total_donations": total_donations
        }
    except Exception as e:
        print(f"Erro ao buscar estatísticas: {e}")
        return {}

async def get_all_donations(skip: int = 0, limit: int = 100):
    """Busca todas as doações"""
    try:
        response = supabase.table("donations").select("*").range(skip, skip + limit).execute()
        return response.data
    except Exception as e:
        print(f"Erro ao buscar doações: {e}")
        return []

async def get_all_feedback(status: Optional[str] = None, skip: int = 0, limit: int = 100):
    """Busca todos os feedbacks"""
    try:
        query = supabase.table("feedback").select("*")
        if status:
            query = query.eq("status", status)
        response = query.range(skip, skip + limit).execute()
        return response.data
    except Exception as e:
        print(f"Erro ao buscar feedbacks: {e}")
        return []

async def update_feedback_status(feedback_id: str, status: str):
    """Atualiza o status de um feedback"""
    try:
        response = supabase.table("feedback").update({"status": status}).eq("id", feedback_id).execute()
        return response.data[0] if response.data else None
    except Exception as e:
        print(f"Erro ao atualizar feedback: {e}")
        return None

# Funções de perfil
async def update_user_profile(user_id: str, profile_data: dict):
    """Atualiza o perfil do usuário"""
    try:
        response = supabase.table("users").update(profile_data).eq("id", user_id).execute()
        return response.data[0] if response.data else None
    except Exception as e:
        print(f"Erro ao atualizar perfil: {e}")
        return None

async def upload_user_avatar(user_id: str, file: UploadFile):
    """Faz upload do avatar do usuário"""
    try:
        # Ler conteúdo do arquivo
        content = await file.read()
        file_ext = file.filename.split(".")[-1]
        
        # Upload para o bucket do Supabase Storage
        file_path = f"avatars/{user_id}.{file_ext}"
        response = supabase.storage.from_("avatars").upload(file_path, content)
        
        if response.get("Key"):
            # Gerar URL pública
            url = supabase.storage.from_("avatars").get_public_url(file_path)
            return url
            
        return None
    except Exception as e:
        print(f"Erro ao fazer upload do avatar: {e}")
        return None

async def create_user_feedback(user_id: str, type: str, title: str, content: str):
    """Cria um novo feedback"""
    try:
        response = supabase.table("feedback").insert({
            "user_id": user_id,
            "type": type,
            "title": title,
            "content": content,
            "status": "pending"
        }).execute()
        return response.data[0] if response.data else None
    except Exception as e:
        print(f"Erro ao criar feedback: {e}")
        return None

async def create_user_donation(user_id: str, type_id: str, amount: float, payment_method: str):
    """Cria uma nova doação"""
    try:
        response = supabase.table("donations").insert({
            "user_id": user_id,
            "type_id": type_id,
            "amount": amount,
            "currency": "BRL",
            "status": "pending",
            "payment_method": payment_method
        }).execute()
        return response.data[0] if response.data else None
    except Exception as e:
        print(f"Erro ao criar doação: {e}")
        return None
