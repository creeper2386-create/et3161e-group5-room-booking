from datetime import date

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, require_roles
from app.api.schemas import UisSyncIn
from app.db.database import get_db
from app.db.models import User
from app.domain.enums import UserRole
from app.services.uis_sync_service import UisSyncService

router = APIRouter(prefix="/api", tags=["UIS Sync & Public Website (UC-18)"])


@router.post("/uis/sync")
def sync_uis(
    payload: UisSyncIn,
    request: Request,
    user: User = Depends(require_roles(UserRole.KHDT_KT_OFFICER, UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    items = [item.model_dump() for item in payload.items]
    return UisSyncService(db).sync_batch(items, user, ip_address=get_client_ip(request))


@router.get("/public/schedule")
def public_schedule(
    target_date: date | None = Query(default=None),
    campus: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict]:
    """Unauthenticated Website schedule exposing ONLY confirmed allocations (BR-06)."""
    return UisSyncService(db).get_public_schedule(target_date=target_date, campus=campus)
