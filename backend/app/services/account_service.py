"""Dashboard accounts: creation, authentication, team management."""

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.passwords import hash_password, verify_password
from app.core.constants import AccountRole
from app.core.exceptions import BadRequestException, ConflictException, NotFoundException
from app.models.account import Account


def normalize_email(email: str) -> str:
    return email.strip().lower()


class AccountService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_email(self, email: str) -> Optional[Account]:
        result = await self.session.execute(select(Account).where(Account.email == normalize_email(email)))
        return result.scalar_one_or_none()

    async def create(self, email: str, password: str, full_name: str, role: str, business_id: Optional[uuid.UUID], commit: bool = True) -> Account:
        if role == AccountRole.SUPER_ADMIN.value and business_id is not None:
            raise BadRequestException(message="A super admin does not belong to a business.")
        if role != AccountRole.SUPER_ADMIN.value and business_id is None:
            raise BadRequestException(message="This role requires a business.")
        if await self.get_by_email(email) is not None:
            raise ConflictException(message="An account with this email already exists.")
        account = Account(
            email=normalize_email(email),
            password_hash=hash_password(password),
            full_name=full_name.strip(),
            role=role,
            business_id=business_id,
        )
        self.session.add(account)
        await self.session.flush()
        if commit:
            await self.session.commit()
        return account

    async def authenticate(self, email: str, password: str) -> Optional[Account]:
        account = await self.get_by_email(email)
        # Hash even when the account doesn't exist, so response time doesn't reveal which emails exist.
        if account is None:
            verify_password(password, "scrypt$16384$8$1$AAAAAAAAAAAAAAAAAAAAAA==$AAAA")
            return None
        if not verify_password(password, account.password_hash) or not account.is_active:
            return None
        account.last_login_at = datetime.now(timezone.utc)
        await self.session.commit()
        return account

    async def change_password(self, account: Account, current_password: str, new_password: str) -> None:
        if not verify_password(current_password, account.password_hash):
            raise BadRequestException(message="Current password is incorrect.")
        account.password_hash = hash_password(new_password)
        await self.session.commit()

    async def list_for_business(self, business_id: uuid.UUID) -> List[Account]:
        result = await self.session.execute(
            select(Account).where(Account.business_id == business_id).order_by(Account.created_at.asc())
        )
        return list(result.scalars().all())

    async def list_all(self, search: str = "", limit: int = 50, offset: int = 0) -> tuple[List[Account], int]:
        stmt = select(Account).options(selectinload(Account.business))
        count = select(func.count(Account.id))
        if search:
            pattern = f"%{search.strip().lower()}%"
            cond = func.lower(Account.email).like(pattern) | func.lower(Account.full_name).like(pattern)
            stmt, count = stmt.where(cond), count.where(cond)
        rows = await self.session.execute(stmt.order_by(Account.created_at.desc()).limit(limit).offset(offset))
        return list(rows.scalars().all()), (await self.session.execute(count)).scalar_one()

    async def get_in_business(self, account_id: uuid.UUID, business_id: uuid.UUID) -> Account:
        account = await self.session.get(Account, account_id)
        if account is None or account.business_id != business_id:
            raise NotFoundException(message="Account not found.")
        return account

    async def count_super_admins(self) -> int:
        result = await self.session.execute(
            select(func.count(Account.id)).where(Account.role == AccountRole.SUPER_ADMIN.value, Account.is_active.is_(True))
        )
        return result.scalar_one()
