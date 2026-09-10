"""Autenticação via Supabase Auth.

O front faz login direto no Supabase (supabase-js) e manda o access token (JWT)
no header `Authorization: Bearer <token>`. Aqui a gente só **verifica** esse token
e carrega o perfil da tabela `public.profiles`.

Dois modos de verificação:
- local (rápido): HS256 com `SUPABASE_JWT_SECRET` — Dashboard → Settings → API → JWT Secret;
- remoto (fallback): `supabase.auth.get_user(token)` quando o secret não está setado.
"""
from __future__ import annotations

from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from backend.config import settings
from backend.db.supabase import ensure_profile, get_profile

_bearer = HTTPBearer(auto_error=False)


def _decode_local(token: str) -> dict:
    return jwt.decode(
        token,
        settings.SUPABASE_JWT_SECRET,
        algorithms=["HS256"],
        audience="authenticated",
        options={"verify_aud": True},
    )


async def _claims_from_token(token: str) -> Optional[dict]:
    """Valida o token e devolve os claims (sub, email, ...), ou None se inválido."""
    if settings.SUPABASE_JWT_SECRET:
        try:
            return _decode_local(token)
        except JWTError:
            return None
    # Fallback remoto
    try:
        from backend.db.supabase import get_supabase

        res = get_supabase().auth.get_user(token)
        user = getattr(res, "user", None)
        if not user:
            return None
        return {"sub": user.id, "email": user.email}
    except Exception:  # noqa: BLE001
        return None


async def _user_from_token(token: str) -> Optional[dict]:
    claims = await _claims_from_token(token)
    if not claims or not claims.get("sub"):
        return None
    user_id = claims["sub"]
    profile = await get_profile(user_id) or await ensure_profile(
        user_id, email=claims.get("email")
    )
    if not profile:
        return None
    return {
        "id": user_id,
        "email": claims.get("email") or profile.get("email"),
        "username": profile.get("username"),
        "avatar_url": profile.get("avatar_url"),
        "bio": profile.get("bio"),
        "is_admin": bool(profile.get("is_admin")),
        "is_active": True,
        "created_at": profile.get("created_at"),
    }


async def get_current_user(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
) -> dict:
    exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Credenciais inválidas",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not creds or not creds.credentials:
        raise exc
    user = await _user_from_token(creds.credentials)
    if not user:
        raise exc
    return user


async def get_current_active_user(current_user: dict = Depends(get_current_user)) -> dict:
    if not current_user.get("is_active"):
        raise HTTPException(status_code=400, detail="Usuário inativo")
    return current_user


async def get_current_active_user_optional(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
) -> Optional[dict]:
    """Usuário autenticado OU None (visitante). Nunca levanta 401."""
    if not creds or not creds.credentials:
        return None
    return await _user_from_token(creds.credentials)
