import os
from fastapi import APIRouter, Depends, HTTPException, status, Body, Header
from typing import List, Dict, Any, Optional
from datetime import datetime
from models import Message, ChatHistory, UserProfile
from auth.security import get_current_active_user, get_current_active_user_optional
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
from chat.schemas_ingame import InGameChatRequest, InGameChatResponse
from chat.service import answer

router = APIRouter(prefix="/chat", tags=["chat"])

MOD_API_TOKEN = os.getenv("MOD_API_TOKEN")

@router.post("/send", response_model=Dict[str, Any])
async def send_message(
    message: str = Body(..., embed=True),
    chat_id: Optional[str] = Body(None, embed=True),
    current_user: Optional[UserProfile] = Depends(get_current_active_user_optional),
):
    """
    Envia uma mensagem e obtém resposta do assistente.
    - Visitante (sem token): responde sem persistir nada.
    - Logado: mantém o fluxo atual (cria/atualiza chat, salva mensagens, estatísticas).
    """
    # 1) Sempre geramos a resposta
    assistant_response = await generate_response(message)

    # 2) Se NÃO estiver autenticado → só retorna a resposta (sem gravar nada)
    if not current_user:
        return {
            "response": assistant_response,
            "chat_id": None,          # sem sessão persistida
            "guest": True
        }

    # 3) Usuário autenticado → seu fluxo atual
    user_id = current_user["id"]

    if not chat_id:
        new_chat = await create_chat(
            user_id=user_id,
            title=message[:30] + "..." if len(message) > 30 else message,
            season="spring",
            day=1,
            last_message=message,
        )
        if not new_chat:
            raise HTTPException(status_code=500, detail="Erro ao criar novo chat")
        chat_id = new_chat["id"]
        await update_user_stats(user_id, increment_sessions=1)
    else:
        await update_chat(chat_id=chat_id, last_message=message)

    user_message = await create_message(
        chat_id=chat_id, user_id=user_id, role="user", content=message
    )
    if not user_message:
        raise HTTPException(status_code=500, detail="Erro ao salvar mensagem")

    assistant_message = await create_message(
        chat_id=chat_id, user_id=user_id, role="assistant", content=assistant_response
    )
    if not assistant_message:
        raise HTTPException(status_code=500, detail="Erro ao salvar resposta")

    await update_user_stats(user_id, increment_messages=2)
    await create_user_log(user_id, "chat_send", {"chat_id": chat_id})

    return {"response": assistant_response, "chat_id": chat_id, "guest": False}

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


@router.post("/ingame")
async def chat_ingame(
    payload: Dict[str, Any] = Body(...),
    x_game_token: Optional[str] = Header(default=None),
):
    if MOD_API_TOKEN and x_game_token != MOD_API_TOKEN:
        raise HTTPException(status_code=401, detail="Unauthorized")

    msg = (payload.get("message") or "").strip()
    if not msg:
        raise HTTPException(status_code=400, detail="Campo 'message' obrigatório.")

    game = payload.get("player") or {}
    prefixo = (
        f"[Contexto do jogo]\n"
        f"Jogador: {game.get('name')}\n"
        f"Local: {game.get('location')} | Estação: {game.get('season')} | Clima: {game.get('weather')}\n"
        f"Dia/Ano: {game.get('day')}/{game.get('year')}\n\n"
    ) if game else ""

    reply = await generate_response(f"{prefixo}Pergunta: {msg}")
    return {"response": reply}