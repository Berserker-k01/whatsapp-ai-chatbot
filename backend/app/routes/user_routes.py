"""WhatsApp contacts of the current business."""

import csv
import io
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import Tenant, get_tenant, require_manager
from app.db.session import get_db
from app.schemas.response_schema import SuccessResponse
from app.schemas.user_schema import ImportResult, PaginatedUsers, UserCreate, UserRead, UserUpdate, normalize_phone, normalize_tags
from app.services.user_service import UserService
from app.utils.response_utils import build_success_response

router = APIRouter(prefix="/users", tags=["Contacts"])

MAX_IMPORT_BYTES = 2 * 1024 * 1024


@router.get("", response_model=SuccessResponse[PaginatedUsers])
async def list_users(
    search: Optional[str] = Query(default=None, max_length=100),
    tag: Optional[str] = Query(default=None, max_length=40),
    opted_in: Optional[bool] = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    tenant: Tenant = Depends(get_tenant),
    db: AsyncSession = Depends(get_db),
) -> dict:
    rows, total = await UserService(db).search(tenant.business_id, search, tag, opted_in, limit, offset)
    return build_success_response(
        message="Contacts retrieved.",
        data=PaginatedUsers(items=[UserRead.model_validate(r) for r in rows], total=total, limit=limit, offset=offset),
    )


@router.get("/tags", response_model=SuccessResponse[list[dict]])
async def list_tags(tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    return build_success_response(message="Tags retrieved.", data=await UserService(db).all_tags(tenant.business_id))


@router.post("", response_model=SuccessResponse[UserRead], status_code=status.HTTP_201_CREATED)
async def create_user(payload: UserCreate, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    extra = payload.model_dump(exclude={"phone_number", "name"})
    user = await UserService(db).create_user(tenant.business_id, phone_number=payload.phone_number, name=payload.name, **extra)
    return build_success_response(message="Contact created.", data=UserRead.model_validate(user))


@router.post("/import", response_model=SuccessResponse[ImportResult])
async def import_users(file: UploadFile = File(...), tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    """
    CSV with a header row. Recognised columns: phone (required), name,
    email, tags. Existing numbers are updated (name/email filled, tags merged).
    """
    raw = await file.read(MAX_IMPORT_BYTES + 1)
    if len(raw) > MAX_IMPORT_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="File too large (2 MB max)")
    text = raw.decode("utf-8-sig", errors="replace")
    sample = text[:2048]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    columns = {(c or "").strip().lower(): c for c in (reader.fieldnames or [])}
    phone_col = next((columns[k] for k in ("phone", "phone_number", "telephone", "téléphone", "number", "whatsapp") if k in columns), None)
    if phone_col is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The CSV needs a 'phone' column")
    get = lambda row, *names: next(((row.get(columns[n]) or "").strip() for n in names if n in columns), "")

    service = UserService(db)
    created = updated = skipped = 0
    errors: list[str] = []
    for line_no, row in enumerate(reader, start=2):
        try:
            phone = normalize_phone(row.get(phone_col) or "")
        except ValueError:
            skipped += 1
            if len(errors) < 20:
                errors.append(f"Line {line_no}: invalid phone number")
            continue
        name, email, tags = get(row, "name", "nom", "nombre"), get(row, "email", "e-mail"), normalize_tags(get(row, "tags", "tag"))
        existing = await service.repository.get_by_phone_number(tenant.business_id, phone)
        if existing is None:
            existing = await service.repository.create(business_id=tenant.business_id, phone_number=phone, name=name or None)
            existing.email, existing.tags = email or None, tags
            created += 1
        else:
            existing.name = existing.name or name or None
            existing.email = existing.email or email or None
            existing.tags = normalize_tags(",".join(filter(None, [existing.tags, tags])))
            updated += 1
    await db.commit()
    return build_success_response(
        message="Contacts imported.", data=ImportResult(created=created, updated=updated, skipped=skipped, errors=errors)
    )


@router.get("/{user_id}", response_model=SuccessResponse[UserRead])
async def get_user(user_id: uuid.UUID, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    user = await UserService(db).get_user(tenant.business_id, user_id)
    return build_success_response(message="Contact retrieved.", data=UserRead.model_validate(user))


@router.patch("/{user_id}", response_model=SuccessResponse[UserRead])
async def update_user(user_id: uuid.UUID, payload: UserUpdate, tenant: Tenant = Depends(get_tenant), db: AsyncSession = Depends(get_db)) -> dict:
    user = await UserService(db).update_user(tenant.business_id, user_id, payload.model_dump(exclude_unset=True))
    return build_success_response(message="Contact updated.", data=UserRead.model_validate(user))


@router.delete("/{user_id}", response_model=SuccessResponse[None])
async def delete_user(user_id: uuid.UUID, tenant: Tenant = Depends(require_manager), db: AsyncSession = Depends(get_db)) -> dict:
    await UserService(db).delete_user(tenant.business_id, user_id)
    return build_success_response(message="Contact deleted.")
