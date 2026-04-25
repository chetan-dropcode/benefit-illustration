"""
app/schemas/auth.py
────────────────────
Request/response schemas for authentication endpoints.
PII fields validated but never echoed back in responses.
"""
from __future__ import annotations

import re
from datetime import date

from pydantic import BaseModel, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=2, max_length=100)
    date_of_birth: date
    mobile_number: str = Field(min_length=10, max_length=15)

    @field_validator("mobile_number")
    @classmethod
    def validate_mobile(cls, v: str) -> str:
        if not re.fullmatch(r"[6-9]\d{9}", v):
            raise ValueError("Mobile number must be a valid 10-digit Indian number.")
        return v

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if not re.search(r"[A-Z]", v):
            raise ValueError("Password must contain at least one uppercase letter.")
        if not re.search(r"\d", v):
            raise ValueError("Password must contain at least one digit.")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int


class UserResponse(BaseModel):
    id: int
    email: str
    # PII is NEVER returned — only masked hints
    name_hint: str        # e.g. "R**** S****"
    mobile_hint: str      # e.g. "98XXXXXX10"

    model_config = {"from_attributes": True}