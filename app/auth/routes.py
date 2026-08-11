import hmac

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.dependencies import get_current_admin
from app.auth.jwt_handler import create_access_token
from app.auth.schemas import CurrentAdminResponse, LoginRequest, TokenResponse
from app.config.settings import get_settings

router = APIRouter(prefix="/auth", tags=["Auth"])
settings = get_settings()


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest) -> TokenResponse:
    valid_username = hmac.compare_digest(payload.username, settings.admin_username)
    valid_password = hmac.compare_digest(payload.password, settings.admin_password)
    if not (valid_username and valid_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")

    token = create_access_token(subject=payload.username)
    return TokenResponse(access_token=token)


@router.get("/me", response_model=CurrentAdminResponse)
async def get_me(current_admin: str = Depends(get_current_admin)) -> CurrentAdminResponse:
    return CurrentAdminResponse(username=current_admin)
