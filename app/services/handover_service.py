"""P. CSVC handover, Check-in, No-Show auto-release & maintenance (Stages B4-B6, UC-15..17)."""

import json
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import utc_now
from app.db.models import Room, RoomAllocation, RoomRequest, User
from app.domain.enums import (
    ACTIVE_ALLOCATION_STATUSES,
    AllocationStatus,
    RoomRequestStatus,
    RoomStatus,
    UserRole,
    shift_label,
)
from app.domain.exceptions import ConflictError, NotFoundError, ValidationError
from app.domain.rules import CheckInWindowStrategy
from app.integrations.notification_observer import NotificationDispatcher, NotificationEvent
from app.repositories.sql_repositories import (
    SqlAuditRepository,
    SqlConfigRepository,
    SqlNotificationSink,
)


class HandoverService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.configs = SqlConfigRepository(db)
        self.audit = SqlAuditRepository(db)
        self.notifier = NotificationDispatcher.with_sql_sink(SqlNotificationSink(db))
        self.checkin_rule = CheckInWindowStrategy()

    def _notify_officers(self, subject: str, body: str, request_id: int | None = None) -> None:
        officers = self.db.scalars(
            select(User).where(User.role == UserRole.KHDT_KT_OFFICER.value, User.is_active)
        ).all()
        for officer in officers:
            self.notifier.notify(
                NotificationEvent(
                    recipient_user_id=officer.user_id,
                    request_id=request_id,
                    subject=subject,
                    body=body,
                )
            )

    def get_opening_schedule(
        self,
        alloc_date: date | None = None,
        campus: str | None = None,
        shift: str | None = None,
    ) -> list[dict]:
        query = (
            select(RoomAllocation, Room, RoomRequest)
            .join(Room, RoomAllocation.room_id == Room.room_id)
            .join(RoomRequest, RoomAllocation.request_id == RoomRequest.request_id)
            .where(RoomAllocation.alloc_status.in_(ACTIVE_ALLOCATION_STATUSES))
            .order_by(RoomAllocation.alloc_date.asc(), RoomAllocation.usage_shift.asc())
        )
        if alloc_date:
            query = query.where(RoomAllocation.alloc_date == alloc_date)
        if campus:
            query = query.where(Room.campus == campus)
        if shift:
            query = query.where(RoomAllocation.usage_shift == shift)

        results = []
        for alloc, room, req in self.db.execute(query).all():
            results.append(
                {
                    "allocation_id": alloc.allocation_id,
                    "request_id": req.request_id,
                    "request_code": req.request_code,
                    "course_section_id": req.course_section_id,
                    "room_id": room.room_id,
                    "campus": room.campus,
                    "room_name": room.room_name,
                    "room_status": room.room_status,
                    "equipment": json.loads(room.equipment_json) if room.equipment_json else [],
                    "alloc_date": alloc.alloc_date.isoformat(),
                    "usage_shift": alloc.usage_shift,
                    "shift_label": shift_label(alloc.usage_shift),
                    "alloc_status": alloc.alloc_status,
                    "check_in_time": (
                        alloc.check_in_time.isoformat() if alloc.check_in_time else None
                    ),
                }
            )
        return results

    def mark_ready(
        self, allocation_id: int, actor: User, ip_address: str | None = None
    ) -> RoomAllocation:
        alloc = self.db.get(RoomAllocation, allocation_id)
        if alloc is None:
            raise NotFoundError(f"Allocation #{allocation_id} not found.")
        if alloc.alloc_status != AllocationStatus.CONFIRMED.value:
            raise ConflictError(f"Allocation cannot be marked ready from '{alloc.alloc_status}'.")
        old_status = alloc.alloc_status
        alloc.alloc_status = AllocationStatus.READY_FOR_HANDOVER.value
        alloc.version += 1
        self.audit.append(
            action="ROOM_READY_FOR_HANDOVER",
            actor_id=actor.user_id,
            request_id=alloc.request_id,
            old_status=old_status,
            new_status=alloc.alloc_status,
            details="P. CSVC prepared room & verified equipment checklist (Stage B4).",
            ip_address=ip_address,
        )
        self.db.commit()
        self.db.refresh(alloc)
        return alloc

    def confirm_checkin(
        self,
        allocation_id: int,
        actor: User,
        check_in_at: datetime | None = None,
        enforce_window: bool = False,
        ip_address: str | None = None,
    ) -> RoomAllocation:
        alloc = self.db.get(RoomAllocation, allocation_id)
        if alloc is None:
            raise NotFoundError(f"Allocation #{allocation_id} not found.")
        if alloc.alloc_status not in (
            AllocationStatus.CONFIRMED.value,
            AllocationStatus.READY_FOR_HANDOVER.value,
        ):
            raise ConflictError(f"Cannot check in allocation in status '{alloc.alloc_status}'.")

        ts = check_in_at or utc_now()
        if enforce_window:
            cfg = self.configs.get_rule_config()
            ev = self.checkin_rule.evaluate(alloc.alloc_date, alloc.usage_shift, ts, cfg)
            if not ev.is_valid_window:
                raise ValidationError(ev.reason)

        old_status = alloc.alloc_status
        alloc.alloc_status = AllocationStatus.IN_USE.value
        alloc.check_in_time = ts
        alloc.version += 1
        self.audit.append(
            action="CHECKIN_CONFIRMED",
            actor_id=actor.user_id,
            request_id=alloc.request_id,
            old_status=old_status,
            new_status=alloc.alloc_status,
            details=f"On-site Check-in confirmed at {ts.isoformat()} (Stage B5).",
            ip_address=ip_address,
        )
        self.db.commit()
        self.db.refresh(alloc)
        return alloc

    def complete_handover(
        self,
        allocation_id: int,
        actor: User,
        notes: str = "Returned in good condition.",
        report_fault: bool = False,
        ip_address: str | None = None,
    ) -> RoomAllocation:
        alloc = self.db.get(RoomAllocation, allocation_id)
        if alloc is None:
            raise NotFoundError(f"Allocation #{allocation_id} not found.")
        if alloc.alloc_status != AllocationStatus.IN_USE.value:
            raise ConflictError(
                f"Allocation must be IN_USE to complete handover (status={alloc.alloc_status})."
            )

        old_status = alloc.alloc_status
        now = utc_now()
        alloc.alloc_status = AllocationStatus.COMPLETED.value
        alloc.active_slot_key = None  # Free slot cleanly for future reuse
        alloc.handover_time = now
        alloc.handover_notes = notes
        alloc.published_to_web = False
        alloc.version += 1

        req = self.db.get(RoomRequest, alloc.request_id)
        assert req is not None
        active_remaining = [
            a
            for a in req.allocations
            if a.allocation_id != alloc.allocation_id
            and a.alloc_status in ACTIVE_ALLOCATION_STATUSES
        ]
        if not active_remaining:
            req.status = RoomRequestStatus.COMPLETED.value
            req.closed_at = now

        if report_fault:
            self._lock_room_and_alert(alloc.room_id, notes, actor.user_id, ip_address)

        self.audit.append(
            action="HANDOVER_COMPLETED",
            actor_id=actor.user_id,
            request_id=req.request_id,
            old_status=old_status,
            new_status=alloc.alloc_status,
            details=f"Fault={report_fault}. Notes: {notes}",
            ip_address=ip_address,
        )
        self.db.commit()
        self.db.refresh(alloc)
        return alloc

    def mark_noshow(
        self,
        allocation_id: int,
        actor: User,
        evaluated_at: datetime | None = None,
        enforce_grace: bool = False,
        ip_address: str | None = None,
    ) -> RoomAllocation:
        alloc = self.db.get(RoomAllocation, allocation_id)
        if alloc is None:
            raise NotFoundError(f"Allocation #{allocation_id} not found.")
        if alloc.alloc_status not in (
            AllocationStatus.CONFIRMED.value,
            AllocationStatus.READY_FOR_HANDOVER.value,
        ):
            raise ConflictError(
                f"Cannot mark No-Show for allocation in status '{alloc.alloc_status}'."
            )

        ts = evaluated_at or utc_now()
        if enforce_grace:
            cfg = self.configs.get_rule_config()
            ev = self.checkin_rule.evaluate(alloc.alloc_date, alloc.usage_shift, ts, cfg)
            if not ev.is_noshow_eligible:
                raise ValidationError(
                    f"Grace window has not expired yet ({ev.diff_minutes:.0f} min)."
                )

        old_status = alloc.alloc_status
        alloc.alloc_status = AllocationStatus.NO_SHOW_RELEASED.value
        # Atomically free room slot so it re-enters the live available pool immediately (G3)
        alloc.active_slot_key = None
        alloc.published_to_web = False
        alloc.handover_time = ts
        alloc.handover_notes = f"No-Show auto-released at {ts.isoformat()} (BR-07)."
        alloc.version += 1

        req = self.db.get(RoomRequest, alloc.request_id)
        assert req is not None
        active_remaining = [
            a
            for a in req.allocations
            if a.allocation_id != alloc.allocation_id
            and a.alloc_status in ACTIVE_ALLOCATION_STATUSES
        ]
        if not active_remaining:
            req.status = RoomRequestStatus.NO_SHOW.value
            req.closed_at = ts

        self.audit.append(
            action="NOSHOW_AUTO_RELEASED",
            actor_id=actor.user_id,
            request_id=req.request_id,
            old_status=old_status,
            new_status=alloc.alloc_status,
            details=f"Room slot freed immediately upon No-Show at {ts.isoformat()}.",
            ip_address=ip_address,
        )
        self.notifier.notify(
            NotificationEvent(
                recipient_user_id=req.requester_id,
                request_id=req.request_id,
                subject=f"[{req.request_code}] No-Show Violation & Room Released",
                body=(
                    f"Check-in grace window expired on {alloc.alloc_date} ({alloc.usage_shift}). "
                    "Your reservation was marked No-Show and released back to the available pool."
                ),
            )
        )
        self.db.commit()
        self.db.refresh(alloc)
        return alloc

    def _lock_room_and_alert(
        self, room_id: int, reason: str, actor_id: int, ip_address: str | None = None
    ) -> list[int]:
        room = self.db.get(Room, room_id)
        if room is None:
            raise NotFoundError(f"Room #{room_id} not found.")
        old_status = room.room_status
        room.room_status = RoomStatus.UNDER_MAINTENANCE.value
        impacted = list(
            self.db.scalars(
                select(RoomAllocation).where(
                    RoomAllocation.room_id == room.room_id,
                    RoomAllocation.alloc_status.in_(ACTIVE_ALLOCATION_STATUSES),
                )
            ).all()
        )
        impacted_ids = [a.allocation_id for a in impacted]
        self.audit.append(
            action="ROOM_LOCKED_MAINTENANCE",
            actor_id=actor_id,
            old_status=old_status,
            new_status=room.room_status,
            details=f"Room {room.room_name} locked: {reason}. Impacted={impacted_ids}.",
            ip_address=ip_address,
        )
        if impacted_ids:
            self._notify_officers(
                f"URGENT: Room {room.room_name} Under Maintenance – Swap Needed",
                f"Room {room.room_name} locked ({reason}). "
                f"Upcoming allocations requiring swap (UC-13): {impacted_ids}.",
            )
        return impacted_ids

    def set_room_maintenance(
        self,
        room_id: int,
        actor: User,
        status: str,
        reason: str = "",
        ip_address: str | None = None,
    ) -> dict:
        room = self.db.get(Room, room_id)
        if room is None:
            raise NotFoundError(f"Room #{room_id} not found.")
        target = RoomStatus(status)
        impacted_ids: list[int] = []
        if target == RoomStatus.UNDER_MAINTENANCE:
            impacted_ids = self._lock_room_and_alert(
                room_id, reason or "Equipment fault", actor.user_id, ip_address
            )
        else:
            old_status = room.room_status
            room.room_status = RoomStatus.ACTIVE.value
            self.audit.append(
                action="ROOM_RESTORED_ACTIVE",
                actor_id=actor.user_id,
                old_status=old_status,
                new_status=room.room_status,
                details=f"Room {room.room_name} returned to ACTIVE pool. {reason}",
                ip_address=ip_address,
            )
        self.db.commit()
        return {
            "room_id": room.room_id,
            "room_name": room.room_name,
            "room_status": room.room_status,
            "impacted_allocation_ids": impacted_ids,
        }
