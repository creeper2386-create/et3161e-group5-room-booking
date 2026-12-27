from datetime import date

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user, require_roles
from app.api.schemas import (
    AllocationOut,
    AnnualPlanOut,
    CancelRequestIn,
    CloneRequestIn,
    CreateAnnualPlanIn,
    CreateRequestIn,
    NotificationOut,
    RoomRequestOut,
    UpdateRequestIn,
)
from app.db.database import get_db
from app.db.models import Notification, User
from app.domain.enums import UserRole
from app.services.request_service import RequestService

router = APIRouter(prefix="/api", tags=["Requests & Annual Plans (UC-05..08)"])


@router.get("/requests/lead-time-preview")
def preview_lead_time(
    usage_date: date = Query(...),
    submitted_date: date | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    return RequestService(db).preview_lead_time(usage_date, submitted_date)


@router.post("/requests", response_model=RoomRequestOut, status_code=status.HTTP_201_CREATED)
def create_request(
    payload: CreateRequestIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoomRequestOut:
    req = RequestService(db).create_request(
        user,
        channel=payload.channel,
        course_section_id=payload.course_section_id,
        num_days=payload.num_days,
        usage_date=payload.usage_date,
        shift=payload.shift,
        room_type=payload.room_type,
        min_capacity=payload.min_capacity,
        campus=payload.campus,
        reason=payload.reason,
        preferred_room_id=payload.preferred_room_id,
        missed_date=payload.missed_date,
        missed_shift=payload.missed_shift,
        missed_reason=payload.missed_reason,
        ip_address=get_client_ip(request),
    )
    return RoomRequestOut.model_validate(req)


@router.get("/requests", response_model=list[RoomRequestOut])
def list_requests(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[RoomRequestOut]:
    rows = RequestService(db).list_my_requests(user)
    return [RoomRequestOut.model_validate(r) for r in rows]


@router.get("/requests/{request_id}", response_model=RoomRequestOut)
def get_request(
    request_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoomRequestOut:
    return RoomRequestOut.model_validate(RequestService(db).get_request(request_id, user))


@router.get("/requests/{request_id}/allocations", response_model=list[AllocationOut])
def get_request_allocations(
    request_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AllocationOut]:
    svc = RequestService(db)
    svc.get_request(request_id, user)
    return [AllocationOut.model_validate(a) for a in svc.get_allocations_for_request(request_id)]


@router.put("/requests/{request_id}", response_model=RoomRequestOut)
def update_request(
    request_id: int,
    payload: UpdateRequestIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoomRequestOut:
    req = RequestService(db).update_request(
        request_id,
        user,
        usage_date=payload.usage_date,
        shift=payload.shift,
        num_days=payload.num_days,
        course_section_id=payload.course_section_id,
        reason=payload.reason,
        missed_date=payload.missed_date,
        missed_shift=payload.missed_shift,
        missed_reason=payload.missed_reason,
        ip_address=get_client_ip(request),
    )
    return RoomRequestOut.model_validate(req)


@router.post("/requests/{request_id}/cancel", response_model=RoomRequestOut)
def cancel_request(
    request_id: int,
    payload: CancelRequestIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoomRequestOut:
    req = RequestService(db).cancel_request(
        request_id, user, payload.reason, ip_address=get_client_ip(request)
    )
    return RoomRequestOut.model_validate(req)


@router.post(
    "/requests/{request_id}/clone",
    response_model=RoomRequestOut,
    status_code=status.HTTP_201_CREATED,
)
def clone_request(
    request_id: int,
    payload: CloneRequestIn,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoomRequestOut:
    req = RequestService(db).clone_request(
        request_id,
        user,
        payload.new_usage_date,
        payload.new_shift,
        ip_address=get_client_ip(request),
    )
    return RoomRequestOut.model_validate(req)


@router.post("/annual-plans", response_model=AnnualPlanOut, status_code=status.HTTP_201_CREATED)
def create_annual_plan(
    payload: CreateAnnualPlanIn,
    request: Request,
    user: User = Depends(
        require_roles(
            UserRole.LECTURER_STAFF,
            UserRole.UNIT_LEADER,
            UserRole.KHDT_KT_OFFICER,
            UserRole.SYSTEM_ADMIN,
        )
    ),
    db: Session = Depends(get_db),
) -> AnnualPlanOut:
    items = [
        {**item.model_dump(exclude={"usage_date"}), "usage_date": item.usage_date.isoformat()}
        for item in payload.items
    ]
    plan = RequestService(db).create_annual_plan(
        user,
        academic_year=payload.academic_year,
        title=payload.title,
        items=items,
        submitted_at=payload.submitted_at,
        overdue_justification=payload.overdue_justification,
        ip_address=get_client_ip(request),
    )
    return AnnualPlanOut.model_validate(plan)


@router.get("/annual-plans", response_model=list[AnnualPlanOut])
def list_annual_plans(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AnnualPlanOut]:
    return [AnnualPlanOut.model_validate(p) for p in RequestService(db).list_annual_plans(user)]


@router.get("/notifications", response_model=list[NotificationOut])
def my_notifications(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[NotificationOut]:
    return [
        NotificationOut.model_validate(n) for n in RequestService(db).get_my_notifications(user)
    ]


@router.post("/notifications/read-all")
def mark_all_notifications_read(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    result = db.execute(
        update(Notification)
        .where(Notification.user_id == user.user_id, Notification.is_read.is_(False))
        .values(is_read=True)
    )
    db.commit()
    return {"updated": result.rowcount or 0}
