"""Password hashing (bcrypt) and JWT issuing/verification.

Pure helpers — they do not touch the database. Models import these to keep the
ORM layer independent of crypto details.
"""
from __future__ import annotations

import datetime as dt
import uuid
from typing import Any

import bcrypt
import jwt
from django.conf import settings


# --- Password hashing -------------------------------------------------------

def hash_password(plain: str) -> str:
    """Return a bcrypt hash for the given password (utf-8 string)."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(plain.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    if not plain or not hashed:
        return False
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


# --- JWT --------------------------------------------------------------------

def issue_access_token(user_id: int, jti: uuid.UUID) -> tuple[str, dt.datetime]:
    """Issue a signed JWT. Returns (token, expires_at)."""
    now = dt.datetime.now(dt.timezone.utc)
    expires_at = now + dt.timedelta(minutes=settings.JWT_ACCESS_TTL_MINUTES)
    payload = {
        "sub": str(user_id),
        "jti": str(jti),
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "type": "access",
    }
    token = jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    return token, expires_at


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT. Raises jwt.PyJWTError on failure."""
    return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
