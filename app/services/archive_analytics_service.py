"""Analytics KPIs, AuditLog query & >= 1-year archiving (Stage B7, UC-19, BR-08)."""

import json
import math
import uuid
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import utc_now
from app.db.models import (
    AnnualPlan,
    ArchiveRecord,
    AuditLog,
    RoomAllocation,
    RoomRequest,
    Unit,
    User,
)
from app.domain.enums import (
    CLOSABLE_REQUEST_STATUSES,
    AllocationStatus,
    AnnualPlanStatus,
    RoomRequestStatus,
)
from app.domain.exceptions import NotFoundError, ValidationError
from app.domain.rules import RetentionPolicyStrategy
from app.repositories.sql_repositories import SqlAuditRepository, SqlConfigRepository


class ArchiveAnalyticsService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.configs = SqlConfigRepository(db)
        self.audit = SqlAuditRepository(db)
        self.retention_rule = RetentionPolicyStrategy()

    def compute_kpis(self) -> dict:
        requests = list(self.db.scalars(select(RoomRequest)).all())
        allocs = list(self.db.scalars(select(RoomAllocation)).all())
        units = {u.unit_id: u.unit_name for u in self.db.scalars(select(Unit)).all()}

        total_requests = len(requests)
        urgent_count = sum(1 for r in requests if r.is_urgent)
        allocated_or_done = sum(
            1
            for r in requests
            if r.status
            in (
                RoomRequestStatus.ROOM_ALLOCATED.value,
                RoomRequestStatus.COMPLETED.value,
                RoomRequestStatus.ARCHIVED.value,
            )
        )
        noshow_count = sum(
            1 for a in allocs if a.alloc_status == AllocationStatus.NO_SHOW_RELEASED.value
        )
        completed_shifts = sum(
            1 for a in allocs if a.alloc_status == AllocationStatus.COMPLETED.value
        )

        by_unit: dict[str, dict[str, int]] = {}
        for r in requests:
            name = units.get(r.unit_id, f"Unit#{r.unit_id}")
            bucket = by_unit.setdefault(name, {"total": 0, "urgent": 0, "noshow": 0})
            bucket["total"] += 1
            if r.is_urgent:
                bucket["urgent"] += 1
            if r.status == RoomRequestStatus.NO_SHOW.value:
                bucket["noshow"] += 1

        return {
            "total_requests": total_requests,
            "urgent_requests": urgent_count,
            "urgent_rate_pct": round((urgent_count / total_requests * 100), 1)
            if total_requests
            else 0.0,
            "approved_or_completed_requests": allocated_or_done,
            "total_allocations": len(allocs),
            "completed_shifts": completed_shifts,
            "noshow_shifts": noshow_count,
            "noshow_rate_pct": round((noshow_count / len(allocs) * 100), 1) if allocs else 0.0,
            "by_unit": by_unit,
            "archive_count": len(self.db.scalars(select(ArchiveRecord)).all()),
        }

    def seal_closed_requests(
        self,
        actor: User,
        request_ids: list[int] | None = None,
        ip_address: str | None = None,
    ) -> ArchiveRecord:
        query = select(RoomRequest).where(
            RoomRequest.status.in_(CLOSABLE_REQUEST_STATUSES),
            RoomRequest.archive_id.is_(None),
        )
        if request_ids:
            query = query.where(RoomRequest.request_id.in_(request_ids))
        targets = list(self.db.scalars(query).all())
        if not targets:
            raise ValidationError("No closed unarchived requests found to seal.")

        cfg = self.configs.get_rule_config()
        now = utc_now()
        retain_days = max(365, cfg.archive_retention_days)
        retention_years = max(1, math.ceil(retain_days / 365))
        retain_until = now + timedelta(days=retain_days)

        snapshot = []
        for req in targets:
            logs = list(
                self.db.scalars(
                    select(AuditLog)
                    .where(AuditLog.request_id == req.request_id)
                    .order_by(AuditLog.timestamp.asc())
                ).all()
            )
            snapshot.append(
                {
                    "request_id": req.request_id,
                    "request_code": req.request_code,
                    "channel": req.channel,
                    "course_section_id": req.course_section_id,
                    "status_at_close": req.status,
                    "usage_date": req.usage_date.isoformat(),
                    "allocations": [
                        {
                            "allocation_id": a.allocation_id,
                            "room_id": a.room_id,
                            "alloc_date": a.alloc_date.isoformat(),
                            "usage_shift": a.usage_shift,
                            "alloc_status": a.alloc_status,
                        }
                        for a in req.allocations
                    ],
                    "audit_logs": [
                        {
                            "action": log.action,
                            "old_status": log.old_status,
                            "new_status": log.new_status,
                            "details": log.details,
                            "timestamp": log.timestamp.isoformat(),
                        }
                        for log in logs
                    ],
                }
            )

        archive = ArchiveRecord(
            archive_code=f"ARC-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}",
            retention_years=retention_years,
            closed_at=now,
            retain_until=retain_until,
            storage_location=f"cold-archive/{now.year}/QT13",
            archive_status="SEALED",
            dossier_snapshot_json=json.dumps(snapshot, ensure_ascii=False),
            created_by=actor.user_id,
        )
        self.db.add(archive)
        self.db.flush()

        for req in targets:
            old_status = req.status
            req.status = RoomRequestStatus.ARCHIVED.value
            req.archive_id = archive.archive_id
            req.closed_at = req.closed_at or now
            self.audit.append(
                action="REQUEST_ARCHIVED",
                actor_id=actor.user_id,
                request_id=req.request_id,
                old_status=old_status,
                new_status=req.status,
                details=f"Sealed into {archive.archive_code} until {retain_until.date()}.",
                ip_address=ip_address,
            )

        self.db.commit()
        self.db.refresh(archive)
        return archive

    def list_archives(self) -> list[ArchiveRecord]:
        return list(
            self.db.scalars(select(ArchiveRecord).order_by(ArchiveRecord.closed_at.desc())).all()
        )

    def get_archive(self, archive_id: int) -> ArchiveRecord:
        record = self.db.get(ArchiveRecord, archive_id)
        if record is None:
            raise NotFoundError(f"Archive #{archive_id} not found.")
        return record

    def delete_archive(
        self,
        archive_id: int,
        actor: User,
        as_of: datetime | None = None,
        ip_address: str | None = None,
    ) -> None:
        record = self.get_archive(archive_id)
        now = as_of or utc_now()
        try:
            self.retention_rule.ensure_deletable(record.retain_until, now, record.archive_code)
        except Exception:
            self.audit.append(
                action="ARCHIVE_DELETE_BLOCKED",
                actor_id=actor.user_id,
                details=f"Blocked premature deletion of {record.archive_code} (BR-08).",
                ip_address=ip_address,
            )
            self.db.commit()
            raise

        self.db.delete(record)
        self.audit.append(
            action="ARCHIVE_DELETED_POST_RETENTION",
            actor_id=actor.user_id,
            details=f"Deleted expired archive {record.archive_code} after retention period.",
            ip_address=ip_address,
        )
        self.db.commit()

    def query_audit_logs(self, request_id: int | None = None, limit: int = 200) -> list[AuditLog]:
        query = select(AuditLog).order_by(AuditLog.timestamp.desc()).limit(limit)
        if request_id is not None:
            query = query.where(AuditLog.request_id == request_id)
        return list(self.db.scalars(query).all())

    def export_approved_annual_plans(self) -> list[dict]:
        plans = self.db.scalars(
            select(AnnualPlan).where(
                AnnualPlan.approval_status.in_(
                    {AnnualPlanStatus.UNIT_APPROVED.value, AnnualPlanStatus.RECONCILED.value}
                )
            )
        ).all()
        return [
            {
                "plan_code": p.plan_code,
                "academic_year": p.academic_year,
                "form_code_qt13": p.form_code_qt13,
                "title": p.title,
                "approval_status": p.approval_status,
                "is_overdue_dec": p.is_overdue_dec,
                "items": json.loads(p.items_json) if p.items_json else [],
            }
            for p in plans
        ]
