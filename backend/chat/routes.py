from fastapi import APIRouter, Depends, HTTPException, status, Body
from typing import List, Dict, Any, Optional
from datetime import datetime
from models import Message, ChatHistory, UserProfile, ChatRequest, ChatResponse, HistoryResponse
from auth.security import get_current_active_user
from db.supabase import (
    create_chat,
    get_user_chats,
    update_chat,
    delete_chat,
    create_message,
    get_chat_messages,
    update_user_stats,
    create_user_log
)
from chat.pipeline import generate_response
from rag.history import chat_history_manager

router = APIRouter(prefix="/chat", tags=["chat"])

@router.post("/send", response_model=Dict[str, Any])
async def send_message(
    message: str = Body(..., embed=True),
    current_user = Depends(get_current_active_user),
    chat_id: str = Body(None, embed=True)
):
    """Envia uma mensagem e obtém resposta do assistente"""
    user_id = current_user["id"]
    
    # Se não houver chat_id, criar um novo chat
    if not chat_id:
        new_chat = await create_chat(
            user_id=user_id,
            title=message[:30] + "..." if len(message) > 30 else message,
            season="spring",  # Temporada padrão
            day=1,  # Dia padrão
            last_message=message
        )
        
        if not new_chat:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Erro ao criar novo chat"
            )
        
        chat_id = new_chat["id"]
        # Incrementar sessões nas estatísticas
        await update_user_stats(user_id, increment_sessions=1)
    else:
        # Atualizar último chat
        await update_chat(chat_id=chat_id, last_message=message)
    
    # Salvar mensagem do usuário
    user_message = await create_message(
        chat_id=chat_id,
        user_id=user_id,
        role="user",
        content=message
    )
    
    if not user_message:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro ao salvar mensagem"
        )
    
    # Gerar resposta do assistente
    assistant_response = await generate_response(message)
    
    # Salvar resposta do assistente
    assistant_message = await create_message(
        chat_id=chat_id,
        user_id=user_id,
        role="assistant",
        content=assistant_response
    )
    
    if not assistant_message:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro ao salvar resposta do assistente"
        )
    
    # Atualizar estatísticas do usuário
    await update_user_stats(user_id, increment_messages=2)
    
    return {
        "response": assistant_response,
        "chat_id": chat_id
    }

@router.get("/history", response_model=List[ChatHistory])
async def get_chat_history(current_user = Depends(get_current_active_user)):
    """Obtém o histórico de chats do usuário"""
    user_id = current_user["id"]
    
    chats = await get_user_chats(user_id)
    
    return chats

@router.get("/messages/{chat_id}", response_model=List[Message])
async def get_messages_by_chat(
    chat_id: str,
    current_user = Depends(get_current_active_user)
):
    """Obtém as mensagens de um chat específico"""
    user_id = current_user["id"]
    
    # Verificar se o chat pertence ao usuário
    chats = await get_user_chats(user_id)
    if not any(chat["id"] == chat_id for chat in chats):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso negado a este chat"
        )
    
    messages = await get_chat_messages(chat_id)
    
    return messages

@router.delete("/history/{chat_id}")
async def delete_chat_history(
    chat_id: str,
    current_user = Depends(get_current_active_user)
):
    """Exclui um chat e suas mensagens"""
    user_id = current_user["id"]
    
    # Verificar se o chat pertence ao usuário
    chats = await get_user_chats(user_id)
    if not any(chat["id"] == chat_id for chat in chats):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso negado a este chat"
        )
    
    success = await delete_chat(chat_id)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro ao excluir chat"
        )
    
    return {"message": "Chat excluído com sucesso"}

@router.post("/chats")
async def create_new_chat(
    title: str,
    current_user: UserProfile = Depends(get_current_active_user)
):
    """Cria um novo chat"""
    try:
        chat = await create_chat(
            user_id=current_user.id,
            title=title,
            season=1,  # Temporada inicial
            day=1      # Dia inicial
        )
        
        if not chat:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Erro ao criar chat"
            )
            
        await create_user_log(current_user.id, "create_chat", {"chat_id": chat["id"]})
        return chat
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.get("/chats")
async def list_user_chats(
    current_user: UserProfile = Depends(get_current_active_user)
):
    """Lista todos os chats do usuário"""
    try:
        chats = await get_user_chats(current_user.id)
        return chats
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.put("/chats/{chat_id}")
async def update_chat_details(
    chat_id: str,
    title: Optional[str] = None,
    current_user: UserProfile = Depends(get_current_active_user)
):
    """Atualiza detalhes do chat"""
    try:
        chat = await update_chat(chat_id, title=title)
        if not chat:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chat não encontrado"
            )
            
        await create_user_log(
            current_user.id,
            "update_chat",
            {"chat_id": chat_id, "title": title}
        )
        return chat
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.delete("/chats/{chat_id}")
async def delete_user_chat(
    chat_id: str,
    current_user: UserProfile = Depends(get_current_active_user)
):
    """Deleta um chat"""
    try:
        success = await delete_chat(chat_id)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chat não encontrado"
            )
            
        await create_user_log(current_user.id, "delete_chat", {"chat_id": chat_id})
        return {"status": "success", "message": "Chat deletado com sucesso"}
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.get("/chats/{chat_id}/messages")
async def list_chat_messages(
    chat_id: str,
    current_user: UserProfile = Depends(get_current_active_user)
):
    """Lista todas as mensagens de um chat"""
    try:
        messages = await get_chat_messages(chat_id)
        return messages
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.get("/history", response_model=HistoryResponse)
async def get_chat_history(
    limit: int = 10,
    current_user = Depends(get_current_active_user)
):
    """
    Retorna o histórico de conversas (compatibilidade com Flask)
    
    Args:
        limit: Número máximo de conversas a retornar
        current_user: Usuário atual
        
    Returns:
        Histórico de conversas
    """
    try:
        user_id = current_user.get("id") if isinstance(current_user, dict) else current_user.id
        conversations = chat_history_manager.get_recent_conversations(limit, user_id)
        return {"history": conversations}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao obter histórico: {str(e)}"
        )
