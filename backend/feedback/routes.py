"""Feedback do app, aberto a visitante e a usuário logado.

Visitante é limitado por IP e logado por usuário (FEEDBACK_RATE_LIMIT). O
corpo é validado aqui (tipo, tamanho), não só no front, porque o endpoint é
público.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status

from backend.auth.security import get_current_active_user_optional
from backend.db.supabase import create_user_feedback, create_user_log
from backend.models import Feedback, FeedbackCreate
from backend.rate_limit import enforce_feedback_limit

router = APIRouter(prefix="/feedback", tags=["feedback"])


@router.post(
    "",
    response_model=Feedback,
    status_code=status.HTTP_201_CREATED,
    summary="Envia um feedback (visitante ou logado)",
    description=(
        "Sem `Authorization` o feedback fica sem autor (`user_id` nulo) e o rate "
        "limit é por IP; logado, fica ligado ao usuário e o limite é por conta."
    ),
    responses={status.HTTP_429_TOO_MANY_REQUESTS: {"description": "Muitos feedbacks enviados"}},
)
async def create_feedback(
    request: Request,
    payload: FeedbackCreate,
    current_user: Optional[dict] = Depends(get_current_active_user_optional),
):
    user_id = current_user["id"] if current_user else None
    enforce_feedback_limit(request, user_id)

    fb = await create_user_feedback(
        user_id=user_id,
        type=payload.type,
        title=(payload.title or "").strip(),
        content=payload.content.strip(),
    )
    if not fb:
        raise HTTPException(status_code=500, detail="Erro ao enviar o feedback")
    if user_id:
        await create_user_log(user_id, "create_feedback")
    return fb
