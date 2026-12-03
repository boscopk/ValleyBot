"""Rotas de conta do usuário.

Signup / login / OAuth acontecem no front, direto com o Supabase Auth.
Aqui só ficam operações sobre um usuário **já autenticado** (perfil, avatar).
Todas exigem `Authorization: Bearer <access token do Supabase>`. Feedback mora
em /feedback (backend/feedback/routes.py), aberto também a visitante.
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, status

from backend.auth.avatar import AvatarTooLarge, read_limited, sniff_image
from backend.auth.security import get_current_active_user
from backend.db.supabase import (
    create_user_log,
    update_profile,
    upload_user_avatar,
)
from backend.rate_limit import enforce_avatar_limit
from backend.models import (
    AvatarResponse,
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
    description="PNG, JPEG, WEBP ou GIF de até 5 MB. O tipo é conferido pelo conteúdo do arquivo.",
    responses={
        **_401,
        status.HTTP_400_BAD_REQUEST: {"description": "Arquivo não é PNG/JPEG/WEBP/GIF"},
        status.HTTP_413_REQUEST_ENTITY_TOO_LARGE: {"description": "Imagem maior que 5 MB"},
        status.HTTP_429_TOO_MANY_REQUESTS: {"description": "Muitas trocas de foto"},
    },
)
async def upload_avatar(
    file: UploadFile,
    current_user: dict = Depends(get_current_active_user),
):
    user_id = current_user["id"]
    enforce_avatar_limit(user_id)
    try:
        content = await read_limited(file)
    except AvatarTooLarge:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Imagem muito grande (máximo de 5 MB)",
        ) from None
    kind = sniff_image(content[:16])
    if not kind:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Envie uma imagem PNG, JPEG, WEBP ou GIF",
        )
    mime, ext = kind
    url = await upload_user_avatar(user_id, content, mime, ext)
    if not url:
        raise HTTPException(status_code=500, detail="Erro ao fazer upload do avatar")
    await update_profile(user_id, {"avatar_url": url})
    await create_user_log(user_id, "upload_avatar")
    return {"avatar_url": url}
