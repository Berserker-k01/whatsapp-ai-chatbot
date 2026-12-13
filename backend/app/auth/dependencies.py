"""
Authentication and tenant-scoping dependencies.

- get_current_account: any signed-in, active account.
- require_super_admin: platform-wide routes (/admin/*).
- get_tenant: the business a request acts on. Business accounts always
  act on their own business; a super admin picks one with the
  X-Business-Id header (the dashboard's "open business" view).
- require_manager: tenant routes that change the business (owner/admin).
"""

import uuid
from dataclasses import dataclass
from typing import Optional

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt_handler import decode_access_token
from app.core.constants import BUSINESS_MANAGER_ROLES
from app.db.session import get_db
from app.models.account import Account
from app.models.business import Business

bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)


async def get_current_account(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> Account:
    if credentials is None:
        raise _unauthorized("Not authenticated")
    account_id = decode_access_token(credentials.credentials)
    if account_id is None:
        raise _unauthorized("Invalid or expired token")
    account = await db.get(Account, account_id)
    if account is None or not account.is_active:
        raise _unauthorized("Account not found or disabled")
    if not account.is_super_admin:
        business = await db.get(Business, account.business_id)
        if business is None or not business.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Business suspended")
    return account


async def require_super_admin(account: Account = Depends(get_current_account)) -> Account:
    if not account.is_super_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Super admin only")
    return account


@dataclass
class Tenant:
    account: Account
    business: Business

    @property
    def business_id(self) -> uuid.UUID:
        return self.business.id

    @property
    def can_manage(self) -> bool:
        return self.account.is_super_admin or self.account.role in BUSINESS_MANAGER_ROLES


async def get_tenant(
    account: Account = Depends(get_current_account),
    db: AsyncSession = Depends(get_db),
    x_business_id: Optional[str] = Header(default=None),
) -> Tenant:
    if account.is_super_admin:
        if not x_business_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Select a business (X-Business-Id header)")
        try:
            business_id = uuid.UUID(x_business_id)
        except ValueError:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid X-Business-Id")
    else:
        business_id = account.business_id

    business = await db.get(Business, business_id)
    if business is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Business not found")
    return Tenant(account=account, business=business)


async def require_manager(tenant: Tenant = Depends(get_tenant)) -> Tenant:
    if not tenant.can_manage:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Owner or admin role required")
    return tenant
