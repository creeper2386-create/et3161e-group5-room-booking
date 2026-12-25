from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, require_roles
from app.api.schemas import ArchiveOut, AuditLogOut, SealArchiveIn
from app.db.database import get_db
from app.db.models import User
from app.domain.enums import UserRole
from app.services.archive_analytics_service import ArchiveAnalyticsService

router = APIRouter(prefix="/api", tags=["Analytics, Audit & Archiving (UC-19)"])

OFFICER_ADMIN = (UserRole.KHDT_KT_OFFICER, UserRole.SYSTEM_ADMIN)


@router.get("/analytics/kpi")
def get_kpis(
    _user: User = Depends(require_roles(*OFFICER_ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    return ArchiveAnalyticsService(db).compute_kpis()


@router.post("/archives/seal", response_model=ArchiveOut, status_code=status.HTTP_201_CREATED)
def seal_archive(
    payload: SealArchiveIn,
    request: Request,
    user: User = Depends(require_roles(*OFFICER_ADMIN)),
    db: Session = Depends(get_db),
) -> ArchiveOut:
    rec = ArchiveAnalyticsService(db).seal_closed_requests(
        user, request_ids=payload.request_ids, ip_address=get_client_ip(request)
    )
    return ArchiveOut.model_validate(rec)


@router.get("/archives", response_model=list[ArchiveOut])
def list_archives(
    _user: User = Depends(require_roles(*OFFICER_ADMIN)),
    db: Session = Depends(get_db),
) -> list[ArchiveOut]:
    return [ArchiveOut.model_validate(a) for a in ArchiveAnalyticsService(db).list_archives()]


@router.get("/archives/{archive_id}", response_model=ArchiveOut)
def get_archive(
    archive_id: int,
    _user: User = Depends(require_roles(*OFFICER_ADMIN)),
    db: Session = Depends(get_db),
) -> ArchiveOut:
    return ArchiveOut.model_validate(ArchiveAnalyticsService(db).get_archive(archive_id))


@router.delete("/archives/{archive_id}")
def delete_archive(
    archive_id: int,
    request: Request,
    as_of: datetime | None = Query(default=None),
    user: User = Depends(require_roles(*OFFICER_ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    ArchiveAnalyticsService(db).delete_archive(
        archive_id, user, as_of=as_of, ip_address=get_client_ip(request)
    )
    return {"deleted": True, "archive_id": archive_id}


@router.get("/audit-logs", response_model=list[AuditLogOut])
def query_audit_logs(
    request_id: int | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    _user: User = Depends(require_roles(*OFFICER_ADMIN)),
    db: Session = Depends(get_db),
) -> list[AuditLogOut]:
    return [
        AuditLogOut.model_validate(log)
        for log in ArchiveAnalyticsService(db).query_audit_logs(request_id=request_id, limit=limit)
    ]


@router.get("/annual-plans/export")
def export_annual_plans(
    _user: User = Depends(require_roles(*OFFICER_ADMIN)),
    db: Session = Depends(get_db),
) -> list[dict]:
    return ArchiveAnalyticsService(db).export_approved_annual_plans()
