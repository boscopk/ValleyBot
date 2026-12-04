"""Rotas administrativas. Exigem usuário logado **e** `is_admin` no perfil."""
from typing import Literal, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.admin import metrics

from backend.auth.security import get_current_active_user
from backend.db.supabase import (
    create_user_log,
    fetch_rows,
    get_all_donations,
    get_all_feedback,
    get_all_users,
    get_system_stats,
    update_feedback_status,
)
from backend.models import (
    AIHealthMetrics,
    Donation,
    DonationMetrics,
    Feedback,
    FeedbackUpdateResponse,
    KnowledgeGap,
    UsageMetrics,
    SystemStats,
    UserProfile,
)

router = APIRouter(prefix="/admin", tags=["admin"])

_403 = {status.HTTP_403_FORBIDDEN: {"description": "Usuário não é administrador"}}


async def get_current_admin_user(current_user: dict = Depends(get_current_active_user)) -> dict:
    if not current_user.get("is_admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Acesso restrito a administradores"
        )
    return current_user


@router.get(
    "/users",
    response_model=List[UserProfile],
    summary="Lista os perfis de usuário (paginado)",
    responses=_403,
)
async def list_users(admin: dict = Depends(get_current_admin_user), skip: int = 0, limit: int = 100):
    return await get_all_users(skip, limit)


@router.get(
    "/stats",
    response_model=SystemStats,
    summary="Contadores do sistema",
    responses=_403,
)
async def get_stats(admin: dict = Depends(get_current_admin_user)):
    return await get_system_stats()


@router.get(
    "/donations",
    response_model=List[Donation],
    summary="Lista as doações (paginado)",
    responses=_403,
)
async def list_donations(
    admin: dict = Depends(get_current_admin_user), skip: int = 0, limit: int = 100
):
    return await get_all_donations(skip, limit)


@router.get(
    "/feedback",
    response_model=List[Feedback],
    summary="Lista os feedbacks (filtro opcional por status)",
    responses=_403,
)
async def list_feedback(
    admin: dict = Depends(get_current_admin_user),
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
):
    return await get_all_feedback(status, skip, limit)


@router.put(
    "/feedback/{feedback_id}",
    response_model=FeedbackUpdateResponse,
    summary="Muda o status de um feedback",
    responses=_403,
)
async def update_feedback(
    feedback_id: str, status: str, admin: dict = Depends(get_current_admin_user)
):
    updated = await update_feedback_status(feedback_id, status)
    if updated:
        await create_user_log(
            admin["id"], "update_feedback", {"feedback_id": feedback_id, "status": status}
        )
    return {"status": "success", "feedback_id": feedback_id}


# --------------------------------------------------------------------------- #
# Métricas
# --------------------------------------------------------------------------- #
_EVENT_COLS = (
    "created_at,event,is_guest,scope,llm_provider,used_fallback,error,"
    "latency_ms,rag_top_score,rag_top_title,low_context,question,question_kind,search_query"
)
_DONATION_COLS = "amount,status,user_id,created_at,updated_at"


def _since(days: int) -> str:
    return metrics.window_start(days).isoformat()


@router.get(
    "/metrics/usage",
    response_model=UsageMetrics,
    summary="Uso por dia: perguntas (visitante/logado), novos usuários e doações pagas",
    responses=_403,
)
async def usage_metrics(
    admin: dict = Depends(get_current_admin_user), days: int = Query(30, ge=1, le=180)
):
    since = _since(days)
    events = await fetch_rows("usage_events", "created_at,event,is_guest", since=since)
    profiles = await fetch_rows("profiles", "created_at", since=since)
    donations = await fetch_rows("donations", _DONATION_COLS, since=since, ts_column="updated_at")
    return metrics.usage_series(days=days, events=events, profiles=profiles, donations=donations)


@router.get(
    "/metrics/ai",
    response_model=AIHealthMetrics,
    summary="Saúde da IA: provedor, fallback, erros, latência, rate limit",
    responses=_403,
)
async def ai_metrics(
    admin: dict = Depends(get_current_admin_user), days: int = Query(7, ge=1, le=90)
):
    events = await fetch_rows("usage_events", _EVENT_COLS, since=_since(days))
    return metrics.ai_health(days=days, events=events)


@router.get(
    "/metrics/donations",
    response_model=DonationMetrics,
    summary="Doações: Pix gerados vs pagos, ticket médio, por mês",
    responses=_403,
)
async def donation_metrics(admin: dict = Depends(get_current_admin_user)):
    donations = await fetch_rows("donations", _DONATION_COLS)
    return metrics.donations_summary(donations)


@router.get(
    "/metrics/gaps",
    response_model=List[KnowledgeGap],
    summary="Lacunas da base: perguntas do jogo em que a busca não achou nada relevante",
    description=(
        "`kind`: `gap` (padrão — lacunas reais), `conversa` (sobre o bot/o chat), "
        "`fora` (fora do tema) ou `all`. `search_query` é a pergunta como foi buscada "
        "(reescrita com o contexto da conversa)."
    ),
    responses=_403,
)
async def knowledge_gaps(
    admin: dict = Depends(get_current_admin_user),
    days: int = Query(30, ge=1, le=180),
    limit: int = Query(50, ge=1, le=200),
    kind: Literal["gap", "conversa", "fora", "all"] = Query("gap"),
):
    events = await fetch_rows("usage_events", _EVENT_COLS, since=_since(days))
    return metrics.knowledge_gaps(events, limit, kind)
