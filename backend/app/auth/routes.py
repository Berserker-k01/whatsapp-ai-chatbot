"""Sign in, self-service sign-up (creates a business + its owner), current account, password change."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_account
from app.auth.jwt_handler import create_access_token
from app.auth.schemas import AccountRead, BusinessRead, ChangePasswordRequest, LoginRequest, MeResponse, RegisterRequest, TokenResponse
from app.config.settings import get_settings
from app.db.session import get_db
from app.models.account import Account
from app.models.business import Business
from app.services.account_service import AccountService
from app.services.business_service import BusinessService

router = APIRouter(prefix="/auth", tags=["Auth"])
settings = get_settings()


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    account = await AccountService(db).authenticate(payload.email, payload.password)
    if account is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not account.is_super_admin:
        business = await db.get(Business, account.business_id)
        if business is None or not business.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Business suspended")
    return TokenResponse(access_token=create_access_token(account.id))


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    if not settings.allow_public_signup:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Sign-up is closed")
    _, owner = await BusinessService(db).create_with_owner(
        name=payload.business_name,
        owner_email=payload.email,
        owner_password=payload.password,
        owner_name=payload.full_name,
        currency=payload.currency,
        language=payload.language,
        country=payload.country,
        timezone=payload.timezone,
        initial_credits=settings.signup_free_credits,
    )
    return TokenResponse(access_token=create_access_token(owner.id))


@router.get("/me", response_model=MeResponse)
async def get_me(account: Account = Depends(get_current_account), db: AsyncSession = Depends(get_db)) -> MeResponse:
    business = await db.get(Business, account.business_id) if account.business_id else None
    return MeResponse(
        account=AccountRead.model_validate(account),
        business=BusinessRead.model_validate(business) if business else None,
    )


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    payload: ChangePasswordRequest, account: Account = Depends(get_current_account), db: AsyncSession = Depends(get_db)
) -> None:
    await AccountService(db).change_password(account, payload.current_password, payload.new_password)
