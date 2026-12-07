import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Request, Response, status

from backend import telemetry
from backend.auth.security import (
    get_current_active_user,
    get_current_active_user_optional,
)
from backend.chat.pipeline import generate_chat_title, generate_response
from backend.chat.suggestions import get_suggestions
from backend.config import settings
from backend.errors import AppError, db_error
from backend.mods import normalize_mods
from backend.db.supabase import (
    create_chat,
    create_imported_chat,
    create_messages_bulk,
    create_user_log,
    delete_chat,
    delete_exchange_by_client_id,
    get_chat_by_import_id,
    get_exchange_by_client_id,
    get_chat_messages,
    get_user_chats,
    insert_messages,
    replace_chat_tail,
    update_chat,
    update_user_stats,
)
from backend.models import (
    ChatCancelRequest,
    ChatEditRequest,
    ChatHistory,
    ChatImportRequest,
    ChatImportResponse,
    ChatRenameRequest,
    ChatSendRequest,
    ChatSendResponse,
    Message,
    SuggestionsResponse,
)
from backend.rate_limit import (
    enforce_auth_chat_limit,
    enforce_cancel_limit,
    enforce_chat_import_limit,
    enforce_guest_chat_limit,
)

from backend.chat.cancel import SendCancelled, is_cancelled, mark_cancelled, run_cancellable

router = APIRouter(prefix="/chat", tags=["chat"])

_GUEST_429 = {
    status.HTTP_429_TOO_MANY_REQUESTS: {
        "description": "Rate limit atingido (visitante por IP, logado por usuário). "
        "Header `Retry-After` indica os segundos."
    }
}
_CHAT_403 = {status.HTTP_403_FORBIDDEN: {"description": "O chat não pertence ao usuário"}}


async def _answer(
    message: str,
    history,
    *,
    is_guest: bool,
    user_id: Optional[str],
    mods: Optional[List[str]] = None,
) -> tuple[str, List[str]]:
    """generate_response + evento de uso pro painel admin (gravado também
    quando o LLM falha — é o que alimenta "Saúde da IA").

    Devolve (resposta, suggest_mods): mods que a pergunta citou mas que não
    estão ligados na conversa — o pipeline anota no evento de telemetria."""
    ev = telemetry.begin()
    started = time.perf_counter()
    try:
        answer = await generate_response(message, history=history, mods=mods or [])
        return answer, list(ev.get("suggest_mods") or [])
    finally:
        telemetry.record_chat(
            ev,
            question=message,
            is_guest=is_guest,
            user_id=user_id,
            latency_ms=int((time.perf_counter() - started) * 1000),
        )


async def _assert_owns_chat(user_id: str, chat_id: str) -> dict:
    chats = await get_user_chats(user_id)
    chat = next((c for c in chats if c["id"] == chat_id), None)
    if not chat:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso negado a este chat")
    return chat


async def _chat_mods(chat: dict, requested: Optional[List[str]]) -> List[str]:
    """Mods desta resposta: os que vieram no pedido (e passam a valer pra
    conversa) ou, se o pedido não mandou, os salvos na conversa."""
    saved = normalize_mods(chat.get("mods"))
    if requested is None:
        return saved
    mods = normalize_mods(requested)
    if mods != saved:
        await update_chat(chat_id=chat["id"], mods=mods, touch=False)
    return mods


@router.post(
    "/send",
    response_model=ChatSendResponse,
    summary="Envia uma mensagem e recebe a resposta do assistente",
    description=(
        "**Visitante** (sem `Authorization`): responde sem persistir nada, sujeito a "
        "rate limit por IP. O front pode mandar `history` para dar contexto "
        "(máx. 20 turnos, 2000 caracteres cada).\n\n"
        "**Logado** (`Authorization: Bearer <token do Supabase>`): cria/atualiza o "
        "chat, salva as mensagens e as estatísticas; o histórico vem do banco e "
        "`chat_id` continua uma conversa existente. Sujeito a rate limit por usuário."
    ),
    responses=_GUEST_429,
)
async def send_message(
    request: Request,
    payload: ChatSendRequest,
    current_user: Optional[dict] = Depends(get_current_active_user_optional),
):
    message = (payload.message or "").strip()
    if not message:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Mensagem vazia")

    # 1) Visitante → rate limit por IP e resposta efêmera
    if not current_user:
        enforce_guest_chat_limit(request)
        guest_history = [t.model_dump() for t in payload.history] if payload.history else None
        guest_cid = str(payload.client_id) if payload.client_id else None
        assistant_response, suggest = await run_cancellable(
            None,
            guest_cid,
            _answer(
                message, guest_history, is_guest=True, user_id=None,
                mods=normalize_mods(payload.mods),
            ),
        )
        return {
            "response": assistant_response, "chat_id": None, "guest": True,
            "suggest_mods": suggest,
        }

    # 2) Usuário autenticado
    user_id = current_user["id"]
    client_id = str(payload.client_id) if payload.client_id else None

    # Reenvio de uma mensagem que já foi respondida e salva (a conexão caiu
    # antes da resposta chegar, a página recarregou...): devolve a mesma, sem
    # gastar LLM nem rate limit e sem gravar de novo.
    if client_id:
        done = await get_exchange_by_client_id(user_id, client_id)
        if done:
            return {"response": done["response"], "chat_id": done["chat_id"], "guest": False}

    # Rate limit por usuário (conta é grátis e trivial de criar).
    enforce_auth_chat_limit(user_id)
    chat_id = payload.chat_id

    is_new_chat = not chat_id
    if is_new_chat:
        db_history: List[Dict[str, str]] = []
        mods = normalize_mods(payload.mods)
    else:
        # chat_id veio do front — confirma que é do usuário antes de continuar.
        chat = await _assert_owns_chat(user_id, chat_id)
        mods = await _chat_mods(chat, payload.mods)
        prior = await get_chat_messages(chat_id) or []
        db_history = [{"role": m["role"], "content": m["content"]} for m in prior]

    # Se o LLM falhar, AnswerUnavailable (503) sobe daqui e NADA é gravado.
    # "Parar" (POST /chat/cancel) interrompe aqui e responde 409, sem salvar nada.
    assistant_response, suggest = await run_cancellable(
        user_id,
        client_id,
        _answer(message, db_history, is_guest=False, user_id=user_id, mods=mods),
    )

    if is_new_chat:
        # Só agora (depois da resposta) dá pra resumir a troca num título curto.
        title = await generate_chat_title(message, assistant_response)
        if is_cancelled(user_id, client_id):
            raise SendCancelled()
        new_chat = await create_chat(
            user_id=user_id, title=title, season="spring", day=1, last_message=message,
            mods=mods,
        )
        if not new_chat:
            raise db_error("criar a conversa")
        chat_id = new_chat["id"]

    # Pergunta + resposta num INSERT só: nunca sobra pergunta sem resposta.
    saved = await insert_messages(
        chat_id,
        user_id,
        [
            {"role": "user", "content": message, "client_id": client_id},
            {"role": "assistant", "content": assistant_response},
        ],
    )
    if saved == "duplicate":
        # Outra requisição com o mesmo client_id terminou primeiro (retry
        # simultâneo): descarta o que esta criou e devolve a que valeu.
        if is_new_chat:
            await delete_chat(chat_id)
        done = await get_exchange_by_client_id(user_id, client_id) if client_id else None
        if done:
            return {"response": done["response"], "chat_id": done["chat_id"], "guest": False}
        raise db_error("salvar a mensagem")
    if saved != "ok":
        if is_new_chat:
            await delete_chat(chat_id)
        raise db_error("salvar a mensagem")
    # O "Parar" chegou enquanto salvava: desfaz (o /cancel pode ter rodado
    # antes do INSERT e não achado nada pra apagar).
    if is_cancelled(user_id, client_id):
        await delete_exchange_by_client_id(user_id, client_id)
        raise SendCancelled()

    if is_new_chat:
        await update_user_stats(user_id, increment_sessions=1)
    else:
        await update_chat(chat_id=chat_id, last_message=message)
    await update_user_stats(user_id, increment_messages=2)
    await create_user_log(user_id, "chat_send", {"chat_id": chat_id})

    return {
        "response": assistant_response, "chat_id": chat_id, "guest": False,
        "suggest_mods": suggest,
    }


def _edit_target_gone() -> AppError:
    return AppError(
        404,
        "message_not_found",
        "Essa pergunta não existe mais nesta conversa — recarregue a página.",
        retryable=False,
    )


@router.post(
    "/edit",
    response_model=ChatSendResponse,
    summary="Edita uma pergunta já enviada e gera a resposta de novo",
    description=(
        "Só logado. Troca a pergunta indicada (`message_id` ou `target_client_id`) pelo "
        "texto novo e **apaga tudo que vinha depois dela** na conversa; a resposta é "
        "gerada só com o histórico de antes da pergunta. O banco só é alterado depois "
        "que a resposta existe, numa transação só (migration 0010): se a IA falhar ou a "
        "pessoa clicar em Parar (`POST /chat/cancel` com o `client_id` novo), a conversa "
        "fica como estava. Idempotente por `client_id`. Conta no rate limit como um envio."
    ),
    responses={
        **_GUEST_429,
        **_CHAT_403,
        status.HTTP_404_NOT_FOUND: {"description": "A pergunta não existe (mais) nesta conversa"},
    },
)
async def edit_message(
    payload: ChatEditRequest,
    current_user=Depends(get_current_active_user),
):
    message = payload.message.strip()
    if not message:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Mensagem vazia")

    user_id = current_user["id"]
    chat_id = payload.chat_id
    client_id = str(payload.client_id)

    # Retry de uma edição que já foi aplicada (a resposta se perdeu no caminho).
    done = await get_exchange_by_client_id(user_id, client_id)
    if done:
        return {"response": done["response"], "chat_id": done["chat_id"], "guest": False}

    enforce_auth_chat_limit(user_id)
    chat = await _assert_owns_chat(user_id, chat_id)
    mods = await _chat_mods(chat, payload.mods)

    prior = await get_chat_messages(chat_id) or []
    if not prior:
        # conversa é da pessoa mas veio vazia: o banco não respondeu
        raise db_error("carregar a conversa")
    target_cid = str(payload.target_client_id) if payload.target_client_id else None
    idx = next(
        (
            i for i, m in enumerate(prior)
            if m["role"] == "user"
            and (
                (payload.message_id and m["id"] == payload.message_id)
                or (target_cid and m.get("client_id") == target_cid)
            )
        ),
        None,
    )
    if idx is None:
        raise _edit_target_gone()
    target_id = prior[idx]["id"]
    history = [{"role": m["role"], "content": m["content"]} for m in prior[:idx]]

    # IA falhou (503) ou Parar (409): sobe daqui, banco intocado.
    answer, suggest = await run_cancellable(
        user_id,
        client_id,
        _answer(message, history, is_guest=False, user_id=user_id, mods=mods),
    )
    if is_cancelled(user_id, client_id):
        raise SendCancelled()

    outcome = await replace_chat_tail(user_id, chat_id, target_id, client_id, message, answer)
    if outcome in ("duplicate", "not_found"):
        # Outra requisição com o mesmo client_id (retry simultâneo) aplicou a
        # edição primeiro — a pergunta antiga já foi apagada por ela. Devolve a
        # que valeu.
        done = await get_exchange_by_client_id(user_id, client_id)
        if done:
            return {"response": done["response"], "chat_id": done["chat_id"], "guest": False}
    if outcome == "duplicate":
        done = await get_exchange_by_client_id(user_id, client_id)
        if done:
            return {"response": done["response"], "chat_id": done["chat_id"], "guest": False}
        raise db_error("salvar a edição")
    if outcome == "not_found":
        # a pergunta sumiu enquanto a IA respondia (apagou a conversa em outra aba...)
        raise _edit_target_gone()
    if outcome != "ok":
        raise db_error("salvar a edição")
    # O Parar chegou durante a gravação: o /cancel apaga a troca nova (a conversa
    # fica cortada antes da pergunta editada) — o front recarrega a conversa.
    if is_cancelled(user_id, client_id):
        await delete_exchange_by_client_id(user_id, client_id)
        raise SendCancelled()

    await update_user_stats(user_id, increment_messages=2)
    await create_user_log(
        user_id, "chat_edit", {"chat_id": chat_id, "removed": len(prior) - idx}
    )
    return {"response": answer, "chat_id": chat_id, "guest": False, "suggest_mods": suggest}


@router.post(
    "/cancel",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Cancela o envio de uma mensagem (botão Parar)",
    description=(
        "Interrompe a geração da resposta da mensagem com esse `client_id` e garante "
        "que ela não fique no histórico: se ainda está gerando, para; se ficar pronta "
        "depois, é descartada; se já tinha sido salva, a pergunta e a resposta são "
        "apagadas (e a conversa também, se ficar vazia). O `/chat/send` correspondente "
        "responde `409 cancelled`. Visitante ou logado; só cancela mensagens da própria "
        "pessoa. Idempotente."
    ),
)
async def cancel_send(
    request: Request,
    payload: ChatCancelRequest,
    current_user: Optional[dict] = Depends(get_current_active_user_optional),
):
    user_id = current_user["id"] if current_user else None
    enforce_cancel_limit(request, user_id)
    client_id = str(payload.client_id)
    mark_cancelled(user_id, client_id)
    if user_id:
        try:
            await delete_exchange_by_client_id(user_id, client_id)
        except Exception:  # noqa: BLE001
            raise db_error("cancelar a mensagem") from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/import",
    response_model=ChatImportResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Salva na conta uma conversa feita como visitante",
    description=(
        "Chamado pelo front logo depois do login/cadastro, com as mensagens que o "
        "visitante trocou antes de entrar — vira um chat novo no histórico. Mesmas "
        "regras por mensagem do `history` de visitante (role user/assistant, até "
        "2000 caracteres), 2 a 40 mensagens, com pelo menos uma de cada role. "
        "**Idempotente por `import_id`**: repetir a chamada com o mesmo id (página "
        "recarregada no meio, duas abas, retry) devolve o mesmo chat, nunca cria "
        "outro — garantido por índice único no banco. Rate limit por usuário."
    ),
    responses={
        status.HTTP_400_BAD_REQUEST: {"description": "Conversa sem pergunta ou sem resposta"},
        status.HTTP_429_TOO_MANY_REQUESTS: {"description": "Rate limit por usuário"},
    },
)
async def import_guest_chat(
    payload: ChatImportRequest,
    current_user=Depends(get_current_active_user),
):
    turns = [t for t in payload.messages if t.content.strip()]
    first_user = next((t for t in turns if t.role == "user"), None)
    first_answer = next((t for t in turns if t.role == "assistant"), None)
    if not first_user or not first_answer:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A conversa precisa ter ao menos uma pergunta e uma resposta",
        )

    user_id = current_user["id"]
    import_id = str(payload.import_id)

    # Já importada (retry/recarregou a página): devolve a mesma, sem gastar
    # rate limit nem LLM.
    existing = await get_chat_by_import_id(user_id, import_id)
    if existing:
        return {"chat_id": existing["id"], "title": existing.get("title") or ""}

    enforce_chat_import_limit(user_id)

    title = await generate_chat_title(first_user.content, first_answer.content)
    last_user = next(t for t in reversed(turns) if t.role == "user")
    outcome, chat = await create_imported_chat(
        user_id=user_id, import_id=import_id, title=title, last_message=last_user.content
    )
    if outcome == "exists" and chat:
        # Outra requisição com o mesmo import_id ganhou a corrida.
        return {"chat_id": chat["id"], "title": chat.get("title") or ""}
    if outcome != "created" or not chat:
        raise db_error("salvar a conversa")
    chat_id = chat["id"]

    # Um INSERT só (atômico). Se falhar, apaga o chat — libera o import_id pro
    # front tentar de novo sem deixar um chat vazio pra trás.
    if not await create_messages_bulk(chat_id, user_id, [t.model_dump() for t in turns]):
        await delete_chat(chat_id)
        raise db_error("salvar a conversa")

    await update_user_stats(user_id, increment_messages=len(turns), increment_sessions=1)
    await create_user_log(user_id, "import_guest_chat", {"chat_id": chat_id, "messages": len(turns)})
    return {"chat_id": chat_id, "title": title}


@router.get(
    "/suggestions",
    response_model=SuggestionsResponse,
    summary="Sugestões de pergunta pra tela inicial (sem chat ainda)",
    description=(
        "Público (não exige login). 4 sugestões sorteadas de um pool gerado por "
        "LLM e cacheado em memória por até 24h — não gera nada na hora da chamada "
        "na maioria das vezes, então não tem custo por visita."
    ),
)
async def chat_suggestions():
    return {"suggestions": await get_suggestions()}


@router.get(
    "/history",
    response_model=List[ChatHistory],
    summary="Lista os chats do usuário logado",
)
async def get_chat_history(current_user=Depends(get_current_active_user)):
    return await get_user_chats(current_user["id"])


@router.get(
    "/messages/{chat_id}",
    response_model=List[Message],
    summary="Mensagens de um chat do usuário logado",
    responses=_CHAT_403,
)
async def get_messages_by_chat(chat_id: str, current_user=Depends(get_current_active_user)):
    await _assert_owns_chat(current_user["id"], chat_id)
    return await get_chat_messages(chat_id)


@router.patch(
    "/history/{chat_id}",
    response_model=ChatHistory,
    summary="Renomeia um chat do usuário logado e/ou troca os mods dele",
    description=(
        "`title` renomeia; `mods` grava o \"Meu jogo\" da conversa na hora (o "
        "clique no chip, sem esperar a próxima pergunta). Trocar só os mods não "
        "sobe a conversa no histórico."
    ),
    responses=_CHAT_403,
)
async def rename_chat_history(
    chat_id: str,
    data: ChatRenameRequest,
    current_user=Depends(get_current_active_user),
):
    await _assert_owns_chat(current_user["id"], chat_id)
    title = data.title.strip() if data.title is not None else None
    if title == "":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Título vazio")
    updated = await update_chat(
        chat_id=chat_id,
        title=title,
        mods=normalize_mods(data.mods) if data.mods is not None else None,
        touch=title is not None,
    )
    if not updated:
        raise db_error("renomear a conversa" if title is not None else "salvar os mods da conversa")
    if title is not None:
        await create_user_log(current_user["id"], "rename_chat", {"chat_id": chat_id})
    return updated


@router.delete(
    "/history/{chat_id}",
    summary="Exclui um chat e suas mensagens",
    responses=_CHAT_403,
)
async def delete_chat_history(chat_id: str, current_user=Depends(get_current_active_user)):
    await _assert_owns_chat(current_user["id"], chat_id)
    if not await delete_chat(chat_id):
        raise db_error("excluir a conversa")
    await create_user_log(current_user["id"], "delete_chat", {"chat_id": chat_id})
    return {"message": "Chat excluído com sucesso"}


@router.post(
    "/ingame",
    response_model=ChatSendResponse,
    summary="Endpoint do mod parqueado (parked/mod)",
    description="Protegido por token no header `X-Game-Token`; sem persistência.",
    responses={status.HTTP_401_UNAUTHORIZED: {"description": "Token do jogo ausente ou inválido"}},
)
async def chat_ingame(
    payload: Dict[str, Any] = Body(...),
    x_game_token: Optional[str] = Header(default=None),
):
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
    return {"response": reply, "chat_id": None, "guest": True}
