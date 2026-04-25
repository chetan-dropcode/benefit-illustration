"""
app/api/auth.py
────────────────
Authentication routes:
  POST /auth/register
  POST /auth/login
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.dependencies import get_db
from app.core.security import (
    create_access_token,
    mask_mobile,
    mask_name,
    verify_password,
    decrypt_pii,
)
from app.db import repositories
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["Authentication"])
settings = get_settings()


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
)
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    """
    Register a new user. PII (name, DOB, mobile) is encrypted before storage.
    Password is hashed with bcrypt. Raw PII is never logged.
    """
    if repositories.get_user_by_email(db, req.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered.",
        )

    user = repositories.create_user(
        db,
        email=req.email,
        password=req.password,
        name=req.name,
        dob=str(req.date_of_birth),
        mobile=req.mobile_number,
    )
    logger.info(
        "New user registered id=%d name=%s mobile=%s",
        user.id,
        mask_name(req.name),       # masked in logs
        mask_mobile(req.mobile_number),
    )

    return UserResponse(
        id=user.id,
        email=user.email,
        name_hint=mask_name(req.name),
        mobile_hint=mask_mobile(req.mobile_number),
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login and receive a JWT access token",
)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """
    Authenticate with email + password. Returns a Bearer JWT token.
    """
    user = repositories.get_user_by_email(db, form_data.username)
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is disabled.",
        )

    token = create_access_token(subject=user.id)
    logger.info("User logged in id=%d", user.id)

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
    )