from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from datetime import timedelta
from typing import Optional
from models import UserCreate, UserLogin, UserOAuth, Token, UserProfile, UserProfileUpdate, UploadFile, Feedback, Donation
from auth.security import (
    verify_password, 
    get_password_hash, 
    create_access_token, 
    ACCESS_TOKEN_EXPIRE_MINUTES,
    get_current_active_user
)
from db.supabase import (
    create_user, 
    create_oauth_user, 
    get_user_by_email,
    create_user_log,
    update_user_profile,
    upload_user_avatar,
    create_user_feedback,
    create_user_donation
)

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/register", response_model=UserProfile)
async def register_user(user_data: UserCreate):
    """Registra um novo usuário"""
    try:
        # Verificar se o email já está em uso
        db_user = await get_user_by_email(user_data.email)
        if db_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email já registrado"
            )
        
        # Criar hash da senha
        hashed_password = get_password_hash(user_data.password)
        
        # Criar usuário no banco
        user = await create_user(
            email=user_data.email,
            username=user_data.username,
            password_hash=hashed_password,
            is_active=True,
            is_admin=False
        )
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Erro ao criar usuário"
            )
        
        # Registrar log
        await create_user_log(user["id"], "register", {"method": "email"})
        
        return UserProfile(
            id=user["id"],
            email=user["email"],
            username=user["username"],
            created_at=user["created_at"],
            is_admin=user.get("is_admin", False)
        )
        
    except HTTPException as e:
        raise e
    except Exception as e:
        print(f"Erro ao criar usuário: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao criar usuário: {str(e)}"
        )

@router.post("/login", response_model=Token)
async def login_for_access_token(form_data: OAuth2PasswordRequestForm = Depends()):
    """Login com email e senha"""
    # Buscar usuário pelo email
    user = await get_user_by_email(form_data.username)  # username é o email no OAuth2PasswordRequestForm
    
    if not user or not verify_password(form_data.password, user.get("password_hash", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou senha incorretos",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Verificar se o usuário está ativo
    if not user.get("is_active", False):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário inativo",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Criar token de acesso
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user["id"]},
        expires_delta=access_token_expires
    )
    
    # Registrar log
    await create_user_log(user["id"], "login", {"method": "email"})
    
    return {"access_token": access_token, "token_type": "bearer"}

@router.post("/oauth/google", response_model=Token)
async def login_with_google(user_data: UserOAuth):
    """Login ou registro com Google"""
    # Verificar se o usuário já existe
    db_user = await get_user_by_email(user_data.email)
    
    if not db_user:
        # Criar novo usuário
        db_user = await create_oauth_user(
            user_data.email,
            user_data.username,
            "google",
            user_data.provider_user_id
        )
        
        if not db_user:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Erro ao criar usuário"
            )
        
        # Registrar log
        await create_user_log(db_user["id"], "register", {"method": "google"})
    
    # Criar token de acesso
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": db_user["id"]},
        expires_delta=access_token_expires
    )
    
    # Registrar log
    await create_user_log(db_user["id"], "login", {"method": "google"})
    
    return {"access_token": access_token, "token_type": "bearer"}

@router.get("/me", response_model=UserProfile)
async def read_users_me(current_user = Depends(get_current_active_user)):
    """Obtém informações do usuário atual"""
    return UserProfile(
        id=current_user["id"],
        email=current_user["email"],
        username=current_user["username"],
        created_at=current_user["created_at"],
        is_admin=current_user["is_admin"]
    )

@router.put("/profile", response_model=UserProfile)
async def update_profile(
    profile_data: UserProfileUpdate,
    current_user: UserProfile = Depends(get_current_active_user)
):
    """Atualiza o perfil do usuário"""
    try:
        updated_user = await update_user_profile(current_user.id, profile_data)
        if not updated_user:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Erro ao atualizar perfil"
            )
        
        await create_user_log(current_user.id, "update_profile")
        return updated_user
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.post("/avatar")
async def upload_avatar(
    file: UploadFile,
    current_user: UserProfile = Depends(get_current_active_user)
):
    """Upload de avatar do usuário"""
    try:
        if not file.content_type.startswith('image/'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Arquivo deve ser uma imagem"
            )
            
        avatar_url = await upload_user_avatar(current_user.id, file)
        if not avatar_url:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Erro ao fazer upload do avatar"
            )
            
        # Atualizar perfil com nova URL do avatar
        profile_data = UserProfileUpdate(avatar_url=avatar_url)
        updated_user = await update_user_profile(current_user.id, profile_data)
        
        await create_user_log(current_user.id, "upload_avatar")
        return {"avatar_url": avatar_url}
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.post("/feedback", response_model=Feedback)
async def create_feedback(
    feedback_data: Feedback,
    current_user: UserProfile = Depends(get_current_active_user)
):
    """Cria um novo feedback"""
    try:
        feedback = await create_user_feedback(
            user_id=current_user.id,
            type=feedback_data.type,
            title=feedback_data.title,
            content=feedback_data.content
        )
        
        if not feedback:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Erro ao criar feedback"
            )
            
        await create_user_log(current_user.id, "create_feedback")
        return feedback
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.post("/donation", response_model=Donation)
async def create_donation(
    donation_data: Donation,
    current_user: UserProfile = Depends(get_current_active_user)
):
    """Cria uma nova doação"""
    try:
        donation = await create_user_donation(
            user_id=current_user.id,
            type_id=donation_data.type_id,
            amount=donation_data.amount,
            payment_method=donation_data.payment_method
        )
        
        if not donation:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Erro ao processar doação"
            )
            
        await create_user_log(current_user.id, "create_donation")
        return donation
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )
