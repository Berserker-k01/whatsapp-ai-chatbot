"""
User service.

Business logic for users: enforces the "phone number must be
unique" rule and translates missing/duplicate data into the
appropriate custom exceptions, before any repository call reaches
the database.
"""

import uuid
from typing import List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictException, NotFoundException
from app.db.repositories.user_repository import UserRepository
from app.models.user import User


class UserService:
    """Encapsulates user-related business rules."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = UserRepository(session)

    async def create_user(self, phone_number: str, name: Optional[str] = None) -> User:
        """
        Creates a new user, raising ConflictException if the phone
        number is already registered.
        """
        existing = await self.repository.get_by_phone_number(phone_number)
        if existing is not None:
            raise ConflictException(
                message="A user with this phone number already exists.",
                details={"phone_number": phone_number},
            )

        user = await self.repository.create(phone_number=phone_number, name=name)
        await self.session.commit()
        return user

    async def get_user(self, user_id: uuid.UUID) -> User:
        """Fetches a user by id, raising NotFoundException if it doesn't exist."""
        user = await self.repository.get_by_id(user_id)
        if user is None:
            raise NotFoundException(message="User not found.", details={"user_id": str(user_id)})
        return user

    async def get_or_create_by_phone(self, phone_number: str, name: Optional[str] = None) -> User:
        """
        Fetches the user with this phone number, creating one if it
        doesn't exist yet.

        Used by the WhatsApp webhook receiver: an incoming message
        from a phone number we've never seen should transparently
        create that user, rather than requiring a separate explicit
        POST /users call first.
        """
        existing = await self.repository.get_by_phone_number(phone_number)
        if existing is not None:
            return existing

        user = await self.repository.create(phone_number=phone_number, name=name)
        await self.session.commit()
        return user

    async def list_users(self, limit: int = 50, offset: int = 0) -> tuple[List[User], int]:
        """Returns a page of users plus the total count, for the admin dashboard's user list."""
        users = await self.repository.get_all(limit=limit, offset=offset)
        total = await self.repository.count_all()
        return users, total
