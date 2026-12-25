"""Unit Leader & Youth Union approval service (Stage B2, UC-09, BR-02, BR-03)."""

import json
import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import utc_now
from app.db.models import AnnualPlan, RoomRequest, User
from app.domain.enums import (
    AnnualPlanStatus,
    RequestChannel,
    RoomRequestStatus,
    UserRole,
)
from app.domain.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.integrations.notification_observer import NotificationDispatcher, NotificationEvent
from app.repositories.sql_repositories import SqlAuditRepository, SqlNotificationSink


class ApprovalService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.audit = SqlAuditRepository(db)
        self.notifier = NotificationDispatcher.with_sql_sink(SqlNotificationSink(db))

    def list_pending(self, actor: User) -> dict:
        pending_requests: list[RoomRequest] = []
        pending_plans: list[AnnualPlan] = []

        if actor.role in (UserRole.YOUTH_UNION.value, UserRole.SYSTEM_ADMIN.value):
            pending_requests = list(
                self.db.scalars(
                    select(RoomRequest)
                    .where(
                        RoomRequest.status == RoomRequestStatus.PENDING_UNIT_APPROVAL.value,
                        RoomRequest.channel == RequestChannel.CLUB_YOUTH_UNION.value,
                    )
                    .order_by(RoomRequest.is_urgent.desc(), RoomRequest.created_at.asc())
                ).all()
            )

        if actor.role in (UserRole.UNIT_LEADER.value, UserRole.SYSTEM_ADMIN.value):
            q = select(AnnualPlan).where(
                AnnualPlan.approval_status == AnnualPlanStatus.PENDING_UNIT_APPROVAL.value
            )
            if actor.role == UserRole.UNIT_LEADER.value:
                q = q.where(AnnualPlan.unit_id == actor.unit_id)
            pending_plans = list(self.db.scalars(q.order_by(AnnualPlan.submitted_at.asc())).all())

        return {"requests": pending_requests, "annual_plans": pending_plans}

    def decide_request(
        self,
        request_id: int,
        actor: User,
        decision: str,
        reason: str = "",
        ip_address: str | None = None,
    ) -> RoomRequest:
        req = self.db.get(RoomRequest, request_id)
        if req is None:
            raise NotFoundError(f"Request #{request_id} not found.")
        if req.status != RoomRequestStatus.PENDING_UNIT_APPROVAL.value:
            raise ConflictError(f"Request is not pending Stage B2 approval (status={req.status}).")
        if (
            actor.role == UserRole.UNIT_LEADER.value
            and req.unit_id != actor.unit_id
        ):
            raise ForbiddenError("Unit Leader can only approve requests within their own unit.")

        normalized = decision.strip().upper()
        if normalized not in ("APPROVE", "REJECT"):
            raise ValidationError("Decision must be 'APPROVE' or 'REJECT'.")

        old_status = req.status
        if normalized == "REJECT":
            if not reason or not reason.strip():
                raise ValidationError("Rejection rationale is mandatory in Stage B2 (UC-09).")
            req.status = RoomRequestStatus.UNIT_REJECTED.value
            req.decision_note = reason.strip()
            req.closed_at = utc_now()
            action = "UNIT_REJECTED"
            msg = (
                f"Request {req.request_code} was rejected at Stage B2. Reason: {req.decision_note}"
            )
        else:
            req.status = RoomRequestStatus.PENDING_KHDT_INTAKE.value
            req.decision_note = reason.strip() if reason else "Approved at Stage B2."
            action = "UNIT_APPROVED"
            msg = (
                f"Request {req.request_code} approved at Stage B2 and routed to P. KHĐT-KT queue."
            )

        self.audit.append(
            action=action,
            actor_id=actor.user_id,
            request_id=req.request_id,
            old_status=old_status,
            new_status=req.status,
            details=req.decision_note or "",
            ip_address=ip_address,
        )
        self.notifier.notify(
            NotificationEvent(
                recipient_user_id=req.requester_id,
                request_id=req.request_id,
                subject=f"[{req.request_code}] Stage B2 Decision: {normalized}",
                body=msg,
            )
        )
        self.db.commit()
        self.db.refresh(req)
        return req

    def decide_annual_plan(
        self,
        plan_id: int,
        actor: User,
        decision: str,
        reason: str = "",
        overdue_justification: str | None = None,
        ip_address: str | None = None,
    ) -> tuple[AnnualPlan, list[RoomRequest]]:
        plan = self.db.get(AnnualPlan, plan_id)
        if plan is None:
            raise NotFoundError(f"Annual plan #{plan_id} not found.")
        if plan.approval_status != AnnualPlanStatus.PENDING_UNIT_APPROVAL.value:
            raise ConflictError(
                f"Annual plan is not pending approval (status={plan.approval_status})."
            )
        if actor.role == UserRole.UNIT_LEADER.value and plan.unit_id != actor.unit_id:
            raise ForbiddenError("Unit Leader can only approve plans within their own unit.")

        normalized = decision.strip().upper()
        if normalized not in ("APPROVE", "REJECT"):
            raise ValidationError("Decision must be 'APPROVE' or 'REJECT'.")

        old_status = plan.approval_status
        spawned: list[RoomRequest] = []
        if normalized == "REJECT":
            if not reason or not reason.strip():
                raise ValidationError(
                    "Mandatory rejection reason required when rejecting QT.13.01 (UC-09, TC-04)."
                )
            plan.approval_status = AnnualPlanStatus.UNIT_REJECTED.value
            plan.rejection_reason = reason.strip()
            plan.approved_by = actor.user_id
            plan.approved_at = utc_now()
            action = "ANNUAL_PLAN_REJECTED"
            msg = f"Annual plan {plan.plan_code} rejected. Reason: {plan.rejection_reason}"
        else:
            just = overdue_justification or plan.overdue_justification
            if plan.is_overdue_dec and (not just or not just.strip()):
                raise ValidationError(
                    "Plan was submitted past December cutoff (BR-02). "
                    "Explicit overdue exception justification is required before approval."
                )
            plan.approval_status = AnnualPlanStatus.UNIT_APPROVED.value
            plan.overdue_justification = just.strip() if just else None
            plan.approved_by = actor.user_id
            plan.approved_at = utc_now()
            action = "ANNUAL_PLAN_APPROVED"

            items = json.loads(plan.items_json) if plan.items_json else []
            for item in items:
                req = RoomRequest(
                    request_code=f"REQ-QT13-{uuid.uuid4().hex[:6].upper()}",
                    channel=RequestChannel.ANNUAL_PLAN_QT1301.value,
                    requester_id=plan.requester_id,
                    unit_id=plan.unit_id,
                    annual_plan_id=plan.plan_id,
                    course_section_id=item.get("course_section_id", plan.plan_code),
                    num_days=int(item.get("num_days", 1)),
                    usage_date=date.fromisoformat(item["usage_date"]),
                    shift=item["shift"],
                    room_type=item.get("room_type", "COMPUTER_LAB"),
                    min_capacity=int(item.get("min_capacity", 30)),
                    campus=item.get("campus", "CS-B"),
                    reason=item.get("reason", plan.title),
                    is_urgent=False,
                    status=RoomRequestStatus.PENDING_KHDT_INTAKE.value,
                    decision_note=f"Approved via {plan.plan_code} (QT.13.01).",
                )
                self.db.add(req)
                self.db.flush()
                spawned.append(req)
                self.audit.append(
                    action="REQUEST_SPAWNED_FROM_QT1301",
                    actor_id=actor.user_id,
                    request_id=req.request_id,
                    old_status=RoomRequestStatus.PENDING_UNIT_APPROVAL.value,
                    new_status=req.status,
                    details=f"Spawned from approved annual plan {plan.plan_code}.",
                    ip_address=ip_address,
                )
            msg = (
                f"Annual plan {plan.plan_code} approved at Stage B2. "
                f"{len(spawned)} request(s) routed to P. KHĐT-KT queue."
            )

        self.audit.append(
            action=action,
            actor_id=actor.user_id,
            old_status=old_status,
            new_status=plan.approval_status,
            details=msg,
            ip_address=ip_address,
        )
        self.notifier.notify(
            NotificationEvent(
                recipient_user_id=plan.requester_id,
                subject=f"[{plan.plan_code}] QT.13.01 Decision: {normalized}",
                body=msg,
            )
        )
        self.db.commit()
        self.db.refresh(plan)
        return plan, spawned
