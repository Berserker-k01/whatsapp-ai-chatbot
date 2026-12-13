"""
Database engine and session management.

Creates a single async engine for the whole application and exposes
a `get_db` FastAPI dependency that yields a scoped AsyncSession per
request. Routes/services never construct sessions themselves --
they depend on `get_db`, which keeps connection lifecycle handling
in exactly one place.
"""

import logging
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config.settings import get_settings

settings = get_settings()
logger = logging.getLogger("app.db")

# Single shared async engine for the application's lifetime.
engine = create_async_engine(
    settings.database_url,
    echo=settings.database_echo,
    future=True,
)

# Factory for creating new AsyncSession instances.
# expire_on_commit=False keeps loaded attributes usable after commit,
# which matters since we often return an object right after saving it.
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency that yields a database session for a single
    request, and guarantees it is closed afterward -- even if the
    request raised an exception.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
