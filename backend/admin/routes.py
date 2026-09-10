"""Rotas administrativas. Exigem usuário logado **e** `is_admin` no perfil."""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status

from backend.auth.security import get_current_active_user
from backend.db.supabase import (
    create_user_log,
    get_all_donations,
    get_all_feedback,
    get_all_users,
    get_system_stats,
    update_feedback_status,
)
from backend.models import (
    Donation,
    Feedback,
    FeedbackUpdateResponse,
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
