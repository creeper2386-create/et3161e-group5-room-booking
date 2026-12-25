"""Request & Annual Plan QT.13.01 service (UC-05, UC-06, UC-07, UC-08, UR-22)."""

import json
import uuid
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import utc_now
from app.db.models import AnnualPlan, Room, RoomAllocation, RoomRequest, User
from app.domain.enums import (
    ACTIVE_ALLOCATION_STATUSES,
    AllocationStatus,
    AnnualPlanStatus,
    RequestChannel,
    RoomRequestStatus,
    RoomStatus,
    UserRole,
)
from app.domain.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.domain.rules import (
    AnnualPlanDeadlineStrategy,
    ApprovalRoutingStrategy,
    LeadTimeRuleStrategy,
    OnlineFormRuleStrategy,
)
from app.integrations.notification_observer import NotificationDispatcher, NotificationEvent
from app.repositories.sql_repositories import (
    SqlAuditRepository,
    SqlConfigRepository,
    SqlNotificationSink,
)


def _gen_code(prefix: str) -> str:
    return f"{prefix}-{utc_now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"


class RequestService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.configs = SqlConfigRepository(db)
        self.audit = SqlAuditRepository(db)
        self.notifier = NotificationDispatcher.with_sql_sink(SqlNotificationSink(db))
        self.lead_time_rule = LeadTimeRuleStrategy()
        self.form_rule = OnlineFormRuleStrategy()
        self.routing_rule = ApprovalRoutingStrategy()
        self.annual_deadline_rule = AnnualPlanDeadlineStrategy()

    def preview_lead_time(self, usage_date: date, submitted_date: date | None = None) -> dict:
        cfg = self.configs.get_rule_config()
        ref_date = submitted_date or date.today()
        ev = self.lead_time_rule.evaluate(ref_date, usage_date, cfg)
        return {
            "submitted_date": ref_date.isoformat(),
            "usage_date": usage_date.isoformat(),
            "working_days": ev.working_days,
            "threshold": cfg.lead_time_working_days,
            "is_urgent": ev.is_urgent,
            "officer_contact": ev.officer_contact,
        }

    def create_request(
        self,
        actor: User,
        *,
        channel: str,
        course_section_id: str,
        num_days: int,
        usage_date: date,
        shift: str,
        room_type: str,
        min_capacity: int,
        campus: str,
        reason: str,
        preferred_room_id: int | None = None,
        missed_date: date | None = None,
        missed_shift: str | None = None,
        missed_reason: str | None = None,
        ip_address: str | None = None,
    ) -> RoomRequest:
        ch = RequestChannel(channel)
        if ch == RequestChannel.ANNUAL_PLAN_QT1301:
            raise ValidationError(
                "Use POST /api/annual-plans to submit Form KHĐTKT.QT.13.01 (UC-07)."
            )
        self.form_rule.validate(
            channel=ch,
            course_section_id=course_section_id,
            num_days=num_days,
            missed_date=missed_date,
            missed_shift=missed_shift,
            missed_reason=missed_reason,
        )
        if preferred_room_id is not None:
            pref_room = self.db.get(Room, preferred_room_id)
            if pref_room is None:
                raise NotFoundError(f"Preferred room #{preferred_room_id} not found.")
            if pref_room.room_status == RoomStatus.UNDER_MAINTENANCE.value:
                raise ConflictError(
                    f"Room {pref_room.room_name} is Under Maintenance and cannot be requested "
                    "(BR-10)."
                )

        cfg = self.configs.get_rule_config()
        lead = self.lead_time_rule.evaluate(date.today(), usage_date, cfg)
        initial_status = self.routing_rule.initial_status(ch)

        req = RoomRequest(
            request_code=_gen_code("REQ"),
            channel=ch.value,
            requester_id=actor.user_id,
            unit_id=actor.unit_id,
            course_section_id=course_section_id.strip(),
            num_days=num_days,
            usage_date=usage_date,
            shift=shift,
            room_type=room_type,
            min_capacity=min_capacity,
            campus=campus,
            preferred_room_id=preferred_room_id,
            reason=reason.strip(),
            missed_date=missed_date,
            missed_shift=missed_shift,
            missed_reason=missed_reason.strip() if missed_reason else None,
            is_urgent=lead.is_urgent,
            urgent_officer_contact=lead.officer_contact,
            status=initial_status.value,
        )
        self.db.add(req)
        self.db.flush()

        self.audit.append(
            action="REQUEST_SUBMITTED_URGENT" if lead.is_urgent else "REQUEST_SUBMITTED",
            actor_id=actor.user_id,
            request_id=req.request_id,
            old_status=None,
            new_status=req.status,
            details=f"Channel={req.channel}, working_days={lead.working_days}, "
            f"section={req.course_section_id}.",
            ip_address=ip_address,
        )

        body = (
            f"Request {req.request_code} submitted for {usage_date.isoformat()} ({shift}). "
            f"Status: {req.status}."
        )
        if lead.officer_contact:
            body += f" {lead.officer_contact}"
        self.notifier.notify(
            NotificationEvent(
                recipient_user_id=actor.user_id,
                request_id=req.request_id,
                subject=f"[{req.request_code}] Request Submitted"
                + (" (URGENT)" if lead.is_urgent else ""),
                body=body,
            )
        )
        self.db.commit()
        self.db.refresh(req)
        return req

    def list_my_requests(self, actor: User) -> list[RoomRequest]:
        query = select(RoomRequest).order_by(RoomRequest.created_at.desc())
        if actor.role not in (UserRole.KHDT_KT_OFFICER.value, UserRole.SYSTEM_ADMIN.value):
            query = query.where(RoomRequest.requester_id == actor.user_id)
        return list(self.db.scalars(query).all())

    def get_request(self, request_id: int, actor: User) -> RoomRequest:
        req = self.db.get(RoomRequest, request_id)
        if req is None:
            raise NotFoundError(f"Request #{request_id} not found.")
        privileged = {
            UserRole.KHDT_KT_OFFICER.value,
            UserRole.SYSTEM_ADMIN.value,
            UserRole.CSVC_STAFF.value,
        }
        if (
            actor.role not in privileged
            and req.requester_id != actor.user_id
            and not (actor.role == UserRole.UNIT_LEADER.value and req.unit_id == actor.unit_id)
            and not (
                actor.role == UserRole.YOUTH_UNION.value
                and req.channel == RequestChannel.CLUB_YOUTH_UNION.value
            )
        ):
            raise ForbiddenError("You are not authorized to view this request.")
        return req

    def update_request(
        self,
        request_id: int,
        actor: User,
        *,
        usage_date: date | None = None,
        shift: str | None = None,
        num_days: int | None = None,
        reason: str | None = None,
        course_section_id: str | None = None,
        missed_date: date | None = None,
        missed_shift: str | None = None,
        missed_reason: str | None = None,
        ip_address: str | None = None,
    ) -> RoomRequest:
        req = self.db.get(RoomRequest, request_id)
        if req is None:
            raise NotFoundError(f"Request #{request_id} not found.")
        if req.requester_id != actor.user_id and actor.role != UserRole.SYSTEM_ADMIN.value:
            raise ForbiddenError("Only the requester can edit this request.")
        editable = {
            RoomRequestStatus.REVISION_REQUESTED.value,
            RoomRequestStatus.PENDING_UNIT_APPROVAL.value,
            RoomRequestStatus.PENDING_KHDT_INTAKE.value,
        }
        if req.status not in editable:
            raise ConflictError(f"Cannot edit request in status '{req.status}'.")

        new_section = course_section_id if course_section_id is not None else req.course_section_id
        new_days = num_days if num_days is not None else req.num_days
        new_missed_date = missed_date if missed_date is not None else req.missed_date
        new_missed_shift = missed_shift if missed_shift is not None else req.missed_shift
        new_missed_reason = missed_reason if missed_reason is not None else req.missed_reason
        self.form_rule.validate(
            channel=RequestChannel(req.channel),
            course_section_id=new_section,
            num_days=new_days,
            missed_date=new_missed_date,
            missed_shift=new_missed_shift,
            missed_reason=new_missed_reason,
        )

        old_status = req.status
        req.course_section_id = new_section.strip()
        req.num_days = new_days
        if usage_date is not None:
            req.usage_date = usage_date
        if shift is not None:
            req.shift = shift
        if reason is not None:
            req.reason = reason.strip()
        req.missed_date = new_missed_date
        req.missed_shift = new_missed_shift
        req.missed_reason = new_missed_reason.strip() if new_missed_reason else None

        cfg = self.configs.get_rule_config()
        lead = self.lead_time_rule.evaluate(date.today(), req.usage_date, cfg)
        req.is_urgent = lead.is_urgent
        req.urgent_officer_contact = lead.officer_contact

        if old_status == RoomRequestStatus.REVISION_REQUESTED.value:
            req.status = RoomRequestStatus.PENDING_KHDT_INTAKE.value

        self.audit.append(
            action="REQUEST_UPDATED",
            actor_id=actor.user_id,
            request_id=req.request_id,
            old_status=old_status,
            new_status=req.status,
            details="Requester edited request details.",
            ip_address=ip_address,
        )
        self.db.commit()
        self.db.refresh(req)
        return req

    def cancel_request(
        self,
        request_id: int,
        actor: User,
        cancel_reason: str = "Cancelled by requester",
        ip_address: str | None = None,
    ) -> RoomRequest:
        req = self.db.get(RoomRequest, request_id)
        if req is None:
            raise NotFoundError(f"Request #{request_id} not found.")
        if req.requester_id != actor.user_id and actor.role not in (
            UserRole.KHDT_KT_OFFICER.value,
            UserRole.SYSTEM_ADMIN.value,
        ):
            raise ForbiddenError("Not authorized to cancel this request.")
        non_cancellable = {
            RoomRequestStatus.COMPLETED.value,
            RoomRequestStatus.ARCHIVED.value,
            RoomRequestStatus.CANCELLED_REVOKED.value,
            RoomRequestStatus.NO_SHOW.value,
        }
        if req.status in non_cancellable:
            raise ConflictError(f"Cannot cancel request in status '{req.status}'.")

        old_status = req.status
        req.status = RoomRequestStatus.CANCELLED_REVOKED.value
        req.decision_note = cancel_reason
        req.closed_at = utc_now()

        # Release any active allocations atomically so the slot returns to the free pool
        for alloc in req.allocations:
            if alloc.alloc_status in ACTIVE_ALLOCATION_STATUSES:
                alloc.alloc_status = AllocationStatus.CANCELLED_REVOKED.value
                alloc.active_slot_key = None
                alloc.published_to_web = False
                alloc.version += 1

        self.audit.append(
            action="REQUEST_CANCELLED",
            actor_id=actor.user_id,
            request_id=req.request_id,
            old_status=old_status,
            new_status=req.status,
            details=cancel_reason,
            ip_address=ip_address,
        )
        self.notifier.notify(
            NotificationEvent(
                recipient_user_id=req.requester_id,
                request_id=req.request_id,
                subject=f"[{req.request_code}] Request Cancelled",
                body=f"Your request was cancelled. Reason: {cancel_reason}",
            )
        )
        self.db.commit()
        self.db.refresh(req)
        return req

    def clone_request(
        self,
        request_id: int,
        actor: User,
        new_usage_date: date,
        new_shift: str | None = None,
        ip_address: str | None = None,
    ) -> RoomRequest:
        src = self.get_request(request_id, actor)
        return self.create_request(
            actor,
            channel=src.channel,
            course_section_id=src.course_section_id,
            num_days=src.num_days,
            usage_date=new_usage_date,
            shift=new_shift or src.shift,
            room_type=src.room_type,
            min_capacity=src.min_capacity,
            campus=src.campus,
            reason=src.reason,
            preferred_room_id=src.preferred_room_id,
            missed_date=src.missed_date,
            missed_shift=src.missed_shift,
            missed_reason=src.missed_reason,
            ip_address=ip_address,
        )

    def create_annual_plan(
        self,
        actor: User,
        *,
        academic_year: int,
        title: str,
        items: list[dict],
        submitted_at: datetime | None = None,
        overdue_justification: str | None = None,
        ip_address: str | None = None,
    ) -> AnnualPlan:
        if not items:
            raise ValidationError("Annual plan QT.13.01 requires at least one planned shift item.")
        cfg = self.configs.get_rule_config()
        sub_ts = submitted_at or utc_now()
        is_overdue = self.annual_deadline_rule.is_overdue(sub_ts, academic_year, cfg)

        plan = AnnualPlan(
            plan_code=_gen_code("QT13"),
            academic_year=academic_year,
            form_code_qt13="KHĐTKT.QT.13.01",
            unit_id=actor.unit_id,
            requester_id=actor.user_id,
            title=title.strip(),
            items_json=json.dumps(items, ensure_ascii=False),
            submitted_at=sub_ts,
            is_overdue_dec=is_overdue,
            overdue_justification=overdue_justification,
            approval_status=AnnualPlanStatus.PENDING_UNIT_APPROVAL.value,
        )
        self.db.add(plan)
        self.db.flush()

        self.audit.append(
            action="ANNUAL_PLAN_SUBMITTED",
            actor_id=actor.user_id,
            old_status=None,
            new_status=plan.approval_status,
            details=(
                f"Submitted {plan.plan_code} (QT.13.01) for {academic_year}. "
                f"overdue_dec={is_overdue}."
            ),
            ip_address=ip_address,
        )
        self.notifier.notify(
            NotificationEvent(
                recipient_user_id=actor.user_id,
                subject=f"[{plan.plan_code}] Annual Plan QT.13.01 Submitted",
                body=(
                    f"Your annual plan '{plan.title}' is pending Unit Leader approval (Stage B2)."
                    + (" WARNING: Submitted past December cutoff (BR-02)." if is_overdue else "")
                ),
            )
        )
        self.db.commit()
        self.db.refresh(plan)
        return plan

    def list_annual_plans(self, actor: User) -> list[AnnualPlan]:
        query = select(AnnualPlan).order_by(AnnualPlan.submitted_at.desc())
        if actor.role not in (UserRole.KHDT_KT_OFFICER.value, UserRole.SYSTEM_ADMIN.value):
            query = query.where(AnnualPlan.unit_id == actor.unit_id)
        return list(self.db.scalars(query).all())

    def get_my_notifications(self, actor: User) -> list:
        from app.db.models import Notification

        return list(
            self.db.scalars(
                select(Notification)
                .where(Notification.user_id == actor.user_id)
                .order_by(Notification.sent_at.desc())
            ).all()
        )

    def get_allocations_for_request(self, request_id: int) -> list[RoomAllocation]:
        return list(
            self.db.scalars(
                select(RoomAllocation).where(RoomAllocation.request_id == request_id)
            ).all()
        )
