from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Request, status

from backend.auth.security import get_current_active_user, get_current_active_user_optional
from backend.chat.pipeline import generate_response
from backend.config import settings
from backend.db.supabase import (
    create_chat,
    create_message,
    create_user_log,
    delete_chat,
    get_chat_messages,
    get_user_chats,
    update_chat,
    update_user_stats,
)
from backend.models import ChatHistory, Message, UserProfile
from backend.rate_limit import enforce_guest_chat_limit

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/send", response_model=Dict[str, Any])
async def send_message(
    request: Request,
    message: str = Body(..., embed=True),
    chat_id: Optional[str] = Body(None, embed=True),
    history: Optional[List[Dict[str, str]]] = Body(None, embed=True),
    current_user: Optional[UserProfile] = Depends(get_current_active_user_optional),
):
    """
    Envia uma mensagem e obtém resposta do assistente.
    - Visitante (sem token): responde sem persistir nada. Sujeito a rate limit por IP.
      O front pode mandar `history` (lista de {role, content}) para dar contexto.
    - Logado: cria/atualiza chat, salva mensagens e estatísticas; o histórico vem do banco.
    """
    message = (message or "").strip()
    if not message:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Mensagem vazia")

    # 1) Visitante → rate limit e resposta efêmera
    if not current_user:
        enforce_guest_chat_limit(request)
        assistant_response = await generate_response(message, history=history)
        return {"response": assistant_response, "chat_id": None, "guest": True}

    # 2) Usuário autenticado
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
        db_history: List[Dict[str, str]] = []
        await update_user_stats(user_id, increment_sessions=1)
    else:
        prior = await get_chat_messages(chat_id) or []
        db_history = [{"role": m["role"], "content": m["content"]} for m in prior]
        await update_chat(chat_id=chat_id, last_message=message)

    assistant_response = await generate_response(message, history=db_history)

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
async def get_chat_history(current_user=Depends(get_current_active_user)):
    """Obtém o histórico de chats do usuário."""
    return await get_user_chats(current_user["id"])


@router.get("/messages/{chat_id}", response_model=List[Message])
async def get_messages_by_chat(chat_id: str, current_user=Depends(get_current_active_user)):
    """Obtém as mensagens de um chat específico."""
    chats = await get_user_chats(current_user["id"])
    if not any(chat["id"] == chat_id for chat in chats):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso negado a este chat")
    return await get_chat_messages(chat_id)


@router.delete("/history/{chat_id}")
async def delete_chat_history(chat_id: str, current_user=Depends(get_current_active_user)):
    """Exclui um chat e suas mensagens."""
    chats = await get_user_chats(current_user["id"])
    if not any(chat["id"] == chat_id for chat in chats):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso negado a este chat")
    if not await delete_chat(chat_id):
        raise HTTPException(status_code=500, detail="Erro ao excluir chat")
    return {"message": "Chat excluído com sucesso"}


@router.post("/ingame")
async def chat_ingame(
    payload: Dict[str, Any] = Body(...),
    x_game_token: Optional[str] = Header(default=None),
):
    """Endpoint do mod parqueado (parked/mod). Protegido por token; sem persistência."""
    if settings.MOD_API_TOKEN and x_game_token != settings.MOD_API_TOKEN:
        raise HTTPException(status_code=401, detail="Unauthorized")

    msg = (payload.get("message") or "").strip()
    if not msg:
        raise HTTPException(status_code=400, detail="Campo 'message' obrigatório.")

    game = payload.get("player") or {}
    prefixo = (
        "[Contexto do jogo]\n"
        f"Jogador: {game.get('name')}\n"
        f"Local: {game.get('location')} | Estação: {game.get('season')} | Clima: {game.get('weather')}\n"
        f"Dia/Ano: {game.get('day')}/{game.get('year')}\n\n"
    ) if game else ""

    reply = await generate_response(f"{prefixo}Pergunta: {msg}")
    return {"response": reply}
