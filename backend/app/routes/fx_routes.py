"""Exchange rates used by the dashboard to show amounts in the user's chosen currency."""

from fastapi import APIRouter, Depends

from app.auth.dependencies import get_current_account
from app.models.account import Account
from app.services.fx_service import get_rates
from app.utils.response_utils import build_success_response

router = APIRouter(tags=["Exchange rates"])


@router.get("/fx/rates")
async def exchange_rates(account: Account = Depends(get_current_account)) -> dict:
    """Rates against `base` (1 base = rate units). `data` is null when no rates could be fetched yet."""
    return build_success_response(message="Exchange rates.", data=await get_rates())
