"""
JWT access tokens for dashboard accounts.

The token only carries the account id ("sub"); role, business and
active status are re-read from the database on every request, so a
suspended account or business loses access immediately.
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt

from app.config.settings import get_settings

settings = get_settings()
ALGORITHM = "HS256"


def create_access_token(account_id: uuid.UUID) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": str(account_id), "iat": now, "exp": now + timedelta(minutes=settings.jwt_expiry_minutes)}
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=ALGORITHM)


def decode_access_token(token: str) -> Optional[uuid.UUID]:
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[ALGORITHM])
        return uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None
