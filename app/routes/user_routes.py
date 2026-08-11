"""
User routes.

Exposes GET/POST endpoints for creating and retrieving users, plus
a paginated list endpoint (Phase 5, admin-dashboard-only).
"""

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_admin
from app.db.session import get_db
from app.schemas.response_schema import SuccessResponse
from app.schemas.user_schema import PaginatedUsers, UserCreate, UserRead
from app.services.user_service import UserService
from app.utils.response_utils import build_success_response

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "",
    response_model=SuccessResponse[PaginatedUsers],
    status_code=status.HTTP_200_OK,
    summary="List users (paginated, admin dashboard)",
)
async def list_users(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
) -> dict:
    """Lists users newest-first, paginated. Requires admin auth (Phase 5)."""
    service = UserService(db)
    users, total = await service.list_users(limit=limit, offset=offset)
    return build_success_response(
        message="Users retrieved successfully.",
        data=PaginatedUsers(items=[UserRead.model_validate(u) for u in users], total=total, limit=limit, offset=offset),
    )


@router.post(
    "",
    response_model=SuccessResponse[UserRead],
    status_code=status.HTTP_201_CREATED,
    summary="Create a new user",
)
async def create_user(payload: UserCreate, db: AsyncSession = Depends(get_db)) -> dict:
    """Creates a new user identified by a unique phone number."""
    service = UserService(db)
    user = await service.create_user(phone_number=payload.phone_number, name=payload.name)
    return build_success_response(message="User created successfully.", data=UserRead.model_validate(user))


@router.get(
    "/{user_id}",
    response_model=SuccessResponse[UserRead],
    status_code=status.HTTP_200_OK,
    summary="Get a user by id",
)
async def get_user(user_id: uuid.UUID, db: AsyncSession = Depends(get_db)) -> dict:
    """Fetches a single user by their id."""
    service = UserService(db)
    user = await service.get_user(user_id)
    return build_success_response(message="User retrieved successfully.", data=UserRead.model_validate(user))
