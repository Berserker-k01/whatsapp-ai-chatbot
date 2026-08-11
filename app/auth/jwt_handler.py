"""
JWT handler for admin dashboard authentication.

Single hardcoded admin identity (from .env), no user table, no
registration. This is intentionally minimal per Phase 5 scope.
"""

from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt

from app.config.settings import get_settings

settings = get_settings()
ALGORITHM = "HS256"


def create_access_token(subject: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expiry_minutes)
    payload = {"sub": subject, "exp": expire, "iat": datetime.now(timezone.utc)}
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=ALGORITHM)


def decode_access_token(token: str) -> Optional[str]:
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[ALGORITHM])
        return payload.get("sub")
    except jwt.PyJWTError:
        return None
