from fastapi import APIRouter, Depends, HTTPException, status
from typing import List, Optional
from datetime import datetime, timedelta

from backend.models import UserProfile, Donation, Feedback
from backend.auth.security import get_current_active_user
from backend.db.supabase import (
    get_all_users,
    get_user_stats,
    get_all_donations,
    get_all_feedback,
    update_feedback_status,
    get_system_stats,
    create_user_log
)

router = APIRouter(prefix="/admin", tags=["admin"])

async def get_current_admin_user(
    current_user: UserProfile = Depends(get_current_active_user)
):
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso restrito a administradores"
        )
    return current_user

@router.get("/users", response_model=List[UserProfile])
async def list_users(
    admin: UserProfile = Depends(get_current_admin_user),
    skip: int = 0,
    limit: int = 100
):
    """Lista todos os usuários do sistema"""
    users = await get_all_users(skip, limit)
    return users

@router.get("/stats")
async def get_stats(admin: UserProfile = Depends(get_current_admin_user)):
    """Obtém estatísticas gerais do sistema"""
    stats = await get_system_stats()
    return stats

@router.get("/donations", response_model=List[Donation])
async def list_donations(
    admin: UserProfile = Depends(get_current_admin_user),
    skip: int = 0,
    limit: int = 100
):
    """Lista todas as doações"""
    donations = await get_all_donations(skip, limit)
    return donations

@router.get("/feedback", response_model=List[Feedback])
async def list_feedback(
    admin: UserProfile = Depends(get_current_admin_user),
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100
):
    """Lista todos os feedbacks"""
    feedback = await get_all_feedback(status, skip, limit)
    return feedback

@router.put("/feedback/{feedback_id}")
async def update_feedback(
    feedback_id: str,
    status: str,
    admin: UserProfile = Depends(get_current_admin_user)
):
    """Atualiza o status de um feedback"""
    updated = await update_feedback_status(feedback_id, status)
    if updated:
        await create_user_log(
            admin.id,
            "update_feedback",
            {"feedback_id": feedback_id, "status": status}
        )
    return {"status": "success", "feedback_id": feedback_id}
