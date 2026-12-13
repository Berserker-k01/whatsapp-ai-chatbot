"""
Startup tasks.

Creates the platform super admin from SUPERADMIN_EMAIL /
SUPERADMIN_PASSWORD (or the legacy ADMIN_PASSWORD) the first time the
server starts with no super admin. Later edits to those variables do
not change an existing account: use the dashboard's password change.
"""

import logging

from app.config.settings import get_settings
from app.core.constants import AccountRole
from app.db.session import AsyncSessionLocal
from app.services.account_service import AccountService

logger = logging.getLogger("app.bootstrap")
settings = get_settings()


async def ensure_super_admin() -> None:
    async with AsyncSessionLocal() as session:
        service = AccountService(session)
        if await service.count_super_admins() > 0:
            return
        password = settings.superadmin_password or settings.admin_password
        if settings.is_production and password == "change-me-please":
            raise RuntimeError("Set SUPERADMIN_PASSWORD before starting in production.")
        await service.create(
            email=settings.superadmin_email,
            password=password,
            full_name="Super admin",
            role=AccountRole.SUPER_ADMIN.value,
            business_id=None,
        )
        logger.warning("Created the platform super admin account %s.", settings.superadmin_email)
