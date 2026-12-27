from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, require_roles
from app.api.schemas import (
    AllocateRoomIn,
    AllocationOut,
    ConflictCheckIn,
    OfficerNoteIn,
    RevokeAllocationIn,
    RoomRequestOut,
    SwapAllocationIn,
)
from app.db.database import get_db
from app.db.models import Room, RoomRequest, User
from app.domain.enums import UserRole, shift_label
from app.domain.exceptions import NotFoundError
from app.services.scheduling_service import SchedulingService

router = APIRouter(prefix="/api/scheduling", tags=["P. KHĐT-KT Scheduling (UC-10..13)"])

SCHEDULER_ROLES = (UserRole.KHDT_KT_OFFICER, UserRole.SYSTEM_ADMIN)


@router.get("/queue", response_model=list[RoomRequestOut])
def intake_queue(
    urgent_only: bool = Query(default=False),
    channel: str | None = Query(default=None),
    campus: str | None = Query(default=None),
    _user: User = Depends(require_roles(*SCHEDULER_ROLES)),
    db: Session = Depends(get_db),
) -> list[RoomRequestOut]:
    rows = SchedulingService(db).list_queue(urgent_only=urgent_only, channel=channel, campus=campus)
    return [RoomRequestOut.model_validate(r) for r in rows]


@router.get("/allocations", response_model=list[AllocationOut])
def active_allocations(
    _user: User = Depends(require_roles(*SCHEDULER_ROLES)),
    db: Session = Depends(get_db),
) -> list[AllocationOut]:
    rows = SchedulingService(db).list_active_allocations()
    out: list[AllocationOut] = []
    for a in rows:
        room = db.get(Room, a.room_id)
        req = db.get(RoomRequest, a.request_id)
        item = AllocationOut.model_validate(a)
        item.room_name = room.room_name if room else None
        item.campus = room.campus if room else None
        item.request_code = req.request_code if req else None
        item.course_section_id = req.course_section_id if req else None
        item.shift_label = shift_label(a.usage_shift)
        out.append(item)
    return out


@router.post("/requests/{request_id}/conflict-check")
def conflict_check(
    request_id: int,
    payload: ConflictCheckIn,
    _user: User = Depends(require_roles(*SCHEDULER_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    req = db.get(RoomRequest, request_id)
    if req is None:
        raise NotFoundError(f"Request #{request_id} not found.")
    return SchedulingService(db).check_slot_conflicts(
        req,
        room_id=payload.room_id,
        alloc_date=payload.alloc_date,
        usage_shift=payload.usage_shift,
        simulate_uis_timeout=payload.simulate_uis_timeout,
    )


@router.post("/requests/{request_id}/allocate")
def allocate_room(
    request_id: int,
    payload: AllocateRoomIn,
    request: Request,
    user: User = Depends(require_roles(*SCHEDULER_ROLES)),
    db: Session = Depends(get_db),
) -> dict:
    slots = [(s.alloc_date, s.usage_shift) for s in payload.slots] if payload.slots else None
    req, allocs = SchedulingService(db).allocate_room(
        request_id,
        user,
        room_id=payload.room_id,
        slots=slots,
        simulate_uis_timeout=payload.simulate_uis_timeout,
        ip_address=get_client_ip(request),
    )
    return {
        "request": RoomRequestOut.model_validate(req).model_dump(mode="json"),
        "allocations": [AllocationOut.model_validate(a).model_dump(mode="json") for a in allocs],
    }


@router.post("/requests/{request_id}/revision", response_model=RoomRequestOut)
def request_revision(
    request_id: int,
    payload: OfficerNoteIn,
    request: Request,
    user: User = Depends(require_roles(*SCHEDULER_ROLES)),
    db: Session = Depends(get_db),
) -> RoomRequestOut:
    req = SchedulingService(db).request_revision(
        request_id, user, payload.note, ip_address=get_client_ip(request)
    )
    return RoomRequestOut.model_validate(req)


@router.post("/requests/{request_id}/reject", response_model=RoomRequestOut)
def reject_request(
    request_id: int,
    payload: OfficerNoteIn,
    request: Request,
    user: User = Depends(require_roles(*SCHEDULER_ROLES)),
    db: Session = Depends(get_db),
) -> RoomRequestOut:
    req = SchedulingService(db).reject_request(
        request_id, user, payload.note, ip_address=get_client_ip(request)
    )
    return RoomRequestOut.model_validate(req)


@router.post("/allocations/{allocation_id}/swap", response_model=AllocationOut)
def swap_allocation(
    allocation_id: int,
    payload: SwapAllocationIn,
    request: Request,
    user: User = Depends(require_roles(*SCHEDULER_ROLES)),
    db: Session = Depends(get_db),
) -> AllocationOut:
    alloc = SchedulingService(db).swap_allocation(
        allocation_id,
        user,
        new_room_id=payload.new_room_id,
        reason=payload.reason,
        new_date=payload.new_date,
        new_shift=payload.new_shift,
        ip_address=get_client_ip(request),
    )
    return AllocationOut.model_validate(alloc)


@router.post("/allocations/{allocation_id}/revoke", response_model=AllocationOut)
def revoke_allocation(
    allocation_id: int,
    payload: RevokeAllocationIn,
    request: Request,
    user: User = Depends(require_roles(*SCHEDULER_ROLES)),
    db: Session = Depends(get_db),
) -> AllocationOut:
    alloc = SchedulingService(db).revoke_allocation(
        allocation_id, user, payload.reason, ip_address=get_client_ip(request)
    )
    return AllocationOut.model_validate(alloc)


@router.post("/expire-stale", response_model=list[RoomRequestOut])
def expire_stale(
    user: User = Depends(require_roles(*SCHEDULER_ROLES)),
    db: Session = Depends(get_db),
) -> list[RoomRequestOut]:
    return [
        RoomRequestOut.model_validate(r) for r in SchedulingService(db).expire_stale_requests(user)
    ]
