"""Rotas de conta do usuário.

Signup / login / OAuth acontecem no front, direto com o Supabase Auth.
Aqui só ficam operações sobre um usuário **já autenticado** (perfil, avatar,
feedback). Todas exigem `Authorization: Bearer <access token do Supabase>`.
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, status

from backend.auth.security import get_current_active_user
from backend.db.supabase import (
    create_user_feedback,
    create_user_log,
    update_profile,
    upload_user_avatar,
)
from backend.models import (
    AvatarResponse,
    Feedback,
    MeResponse,
    UserProfileUpdate,
)

router = APIRouter(prefix="/auth", tags=["auth"])

_401 = {status.HTTP_401_UNAUTHORIZED: {"description": "Token ausente ou inválido"}}


@router.get(
    "/me",
    response_model=MeResponse,
    summary="Dados do usuário logado",
    description="Claims do Supabase + perfil da app (tabela `public.profiles`).",
    responses=_401,
)
async def read_users_me(current_user: dict = Depends(get_current_active_user)):
    return current_user


@router.put(
    "/profile",
    summary="Atualiza o perfil do usuário logado",
    responses=_401,
)
async def update_my_profile(
    data: UserProfileUpdate,
    current_user: dict = Depends(get_current_active_user),
):
    updated = await update_profile(
        current_user["id"], data.model_dump(exclude_unset=True, mode="json")
    )
    if not updated:
        raise HTTPException(status_code=500, detail="Erro ao atualizar perfil")
    await create_user_log(current_user["id"], "update_profile")
    return updated


@router.post(
    "/avatar",
    response_model=AvatarResponse,
    summary="Envia a foto de avatar (multipart)",
    responses={**_401, status.HTTP_400_BAD_REQUEST: {"description": "Arquivo não é imagem"}},
)
async def upload_avatar(
    file: UploadFile,
    current_user: dict = Depends(get_current_active_user),
):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Arquivo deve ser uma imagem"
        )
    url = await upload_user_avatar(current_user["id"], file)
    if not url:
        raise HTTPException(status_code=500, detail="Erro ao fazer upload do avatar")
    await update_profile(current_user["id"], {"avatar_url": url})
    await create_user_log(current_user["id"], "upload_avatar")
    return {"avatar_url": url}


@router.post(
    "/feedback",
    response_model=Feedback,
    status_code=status.HTTP_201_CREATED,
    summary="Registra um feedback do usuário",
    responses=_401,
)
async def create_feedback(
    feedback_data: Feedback,
    current_user: dict = Depends(get_current_active_user),
):
    fb = await create_user_feedback(
        user_id=current_user["id"],
        type=feedback_data.type,
        title=feedback_data.title or "",
        content=feedback_data.content,
    )
    if not fb:
        raise HTTPException(status_code=500, detail="Erro ao criar feedback")
    await create_user_log(current_user["id"], "create_feedback")
    return fb
