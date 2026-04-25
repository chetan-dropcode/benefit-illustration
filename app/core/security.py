"""
app/core/security.py
─────────────────────
Handles:
  • Password hashing (bcrypt)
  • JWT creation / verification
  • PII field encryption / decryption (Fernet symmetric)
  • Masking helpers (for logs / responses)

RULE: Sensitive data (name, DOB, mobile) is NEVER logged in plaintext.
      Always use mask_*() helpers before logging.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from jose import JWTError, jwt
import bcrypt as _bcrypt_lib

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# ─── Password hashing ────────────────────────────────────────────────────────




def hash_password(plain: str) -> str:
    salt = _bcrypt_lib.gensalt()
    return _bcrypt_lib.hashpw(plain[:72].encode(), salt).decode()


def verify_password(plain: str, hashed: str) -> bool:
    return _bcrypt_lib.checkpw(plain[:72].encode(), hashed.encode())


# ─── JWT ─────────────────────────────────────────────────────────────────────

def create_access_token(subject: str | int, extra_claims: dict[str, Any] | None = None) -> str:
    """Create a signed JWT access token."""
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: dict[str, Any] = {"sub": str(subject), "exp": expire}
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and verify JWT. Raises JWTError on failure."""
    return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])


# ─── PII Encryption (Fernet) ─────────────────────────────────────────────────

def _get_fernet() -> Fernet:
    key = settings.ENCRYPTION_KEY
    if not key:
        raise RuntimeError("ENCRYPTION_KEY is not set. Cannot encrypt PII data.")
    return Fernet(key.encode())


def encrypt_pii(value: str) -> str:
    """Encrypt a PII string. Returns base64-encoded ciphertext."""
    if not value:
        return value
    f = _get_fernet()
    return f.encrypt(value.encode()).decode()


def decrypt_pii(ciphertext: str) -> str:
    """Decrypt a PII ciphertext. Returns original plaintext."""
    if not ciphertext:
        return ciphertext
    try:
        f = _get_fernet()
        return f.decrypt(ciphertext.encode()).decode()
    except InvalidToken:
        logger.error("Failed to decrypt PII field — token invalid or key mismatch")
        raise ValueError("Decryption failed")


# ─── Masking helpers (for logs) ──────────────────────────────────────────────

def mask_name(name: str) -> str:
    """e.g. 'Rahul Sharma' → 'R**** S****'"""
    if not name:
        return name
    parts = name.split()
    return " ".join(p[0] + "*" * (len(p) - 1) for p in parts)


def mask_mobile(mobile: str) -> str:
    """e.g. '9876543210' → '98XXXXXX10'"""
    if not mobile or len(mobile) < 4:
        return "XXXX"
    return mobile[:2] + "X" * (len(mobile) - 4) + mobile[-2:]


def mask_dob(dob: str) -> str:
    """e.g. '1990-05-15' → '****-05-**'"""
    if not dob:
        return dob
    parts = dob.split("-")
    if len(parts) == 3:
        return f"****-{parts[1]}-**"
    return "****"