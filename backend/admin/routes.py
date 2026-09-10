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
from backend.models import Donation, Feedback

router = APIRouter(prefix="/admin", tags=["admin"])


async def get_current_admin_user(current_user: dict = Depends(get_current_active_user)) -> dict:
    if not current_user.get("is_admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Acesso restrito a administradores"
        )
    return current_user


@router.get("/users")
async def list_users(admin: dict = Depends(get_current_admin_user), skip: int = 0, limit: int = 100):
    return await get_all_users(skip, limit)


@router.get("/stats")
async def get_stats(admin: dict = Depends(get_current_admin_user)):
    return await get_system_stats()


@router.get("/donations", response_model=List[Donation])
async def list_donations(
    admin: dict = Depends(get_current_admin_user), skip: int = 0, limit: int = 100
):
    return await get_all_donations(skip, limit)


@router.get("/feedback", response_model=List[Feedback])
async def list_feedback(
    admin: dict = Depends(get_current_admin_user),
    status: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
):
    return await get_all_feedback(status, skip, limit)


@router.put("/feedback/{feedback_id}")
async def update_feedback(
    feedback_id: str, status: str, admin: dict = Depends(get_current_admin_user)
):
    updated = await update_feedback_status(feedback_id, status)
    if updated:
        await create_user_log(
            admin["id"], "update_feedback", {"feedback_id": feedback_id, "status": status}
        )
    return {"status": "success", "feedback_id": feedback_id}
