from datetime import date

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, require_roles
from app.api.schemas import (
    AllocationOut,
    CheckInIn,
    CompleteHandoverIn,
    MaintenanceIn,
    NoShowIn,
)
from app.db.database import get_db
from app.db.models import User
from app.domain.enums import UserRole
from app.services.handover_service import HandoverService

router = APIRouter(prefix="/api/handover", tags=["P. CSVC Handover & No-Show (UC-15..17)"])

CSVC_ROLES = (UserRole.CSVC_STAFF, UserRole.SYSTEM_ADMIN)


@router.get("/schedule")
def opening_schedule(
    alloc_date: date | None = Query(default=None),
    campus: str | None = Query(default=None),
    shift: str | None = Query(default=None),
    _user: User = Depends(require_roles(*CSVC_ROLES, UserRole.KHDT_KT_OFFICER)),
    db: Session = Depends(get_db),
) -> list[dict]:
    return HandoverService(db).get_opening_schedule(
        alloc_date=alloc_date, campus=campus, shift=shift
    )


@router.post("/allocations/{allocation_id}/ready", response_model=AllocationOut)
def mark_ready(
    allocation_id: int,
    request: Request,
    user: User = Depends(require_roles(*CSVC_ROLES)),
    db: Session = Depends(get_db),
) -> AllocationOut:
    alloc = HandoverService(db).mark_ready(allocation_id, user, ip_address=get_client_ip(request))
    return AllocationOut.model_validate(alloc)


@router.post("/allocations/{allocation_id}/checkin", response_model=AllocationOut)
def confirm_checkin(
    allocation_id: int,
    payload: CheckInIn,
    request: Request,
    user: User = Depends(require_roles(*CSVC_ROLES)),
    db: Session = Depends(get_db),
) -> AllocationOut:
    alloc = HandoverService(db).confirm_checkin(
        allocation_id,
        user,
        check_in_at=payload.check_in_at,
        enforce_window=payload.enforce_window,
        ip_address=get_client_ip(request),
    )
    return AllocationOut.model_validate(alloc)


@router.post("/allocations/{allocation_id}/complete", response_model=AllocationOut)
def complete_handover(
    allocation_id: int,
    payload: CompleteHandoverIn,
    request: Request,
    user: User = Depends(require_roles(*CSVC_ROLES)),
    db: Session = Depends(get_db),
) -> AllocationOut:
    alloc = HandoverService(db).complete_handover(
        allocation_id,
        user,
        notes=payload.notes,
        report_fault=payload.report_fault,
        ip_address=get_client_ip(request),
    )
    return AllocationOut.model_validate(alloc)


@router.post("/allocations/{allocation_id}/noshow", response_model=AllocationOut)
def mark_noshow(
    allocation_id: int,
    payload: NoShowIn,
    request: Request,
    user: User = Depends(require_roles(*CSVC_ROLES)),
    db: Session = Depends(get_db),
) -> AllocationOut:
    alloc = HandoverService(db).mark_noshow(
        allocation_id,
        user,
        evaluated_at=payload.evaluated_at,
        enforce_grace=payload.enforce_grace,
        ip_address=get_client_ip(request),
    )
    return AllocationOut.model_validate(alloc)


@router.post("/rooms/{room_id}/maintenance")
def set_room_maintenance(
    room_id: int,
    payload: MaintenanceIn,
    request: Request,
    user: User = Depends(require_roles(*CSVC_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    return HandoverService(db).set_room_maintenance(
        room_id,
        user,
        status=payload.room_status,
        reason=payload.reason,
        ip_address=get_client_ip(request),
    )
