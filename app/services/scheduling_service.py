"""P. KHĐT-KT scheduling, conflict detection, atomic allocation & swap (Stage B3, UC-10..13)."""

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import utc_now
from app.db.models import Room, RoomAllocation, RoomRequest, User, make_active_slot_key
from app.domain.enums import (
    ACTIVE_ALLOCATION_STATUSES,
    AllocationStatus,
    RoomRequestStatus,
    RoomStatus,
    UsageShift,
    UserRole,
)
from app.domain.exceptions import ConflictError, NotFoundError, ValidationError
from app.integrations.notification_observer import NotificationDispatcher, NotificationEvent
from app.integrations.uis_adapter import UisAdapter
from app.repositories.sql_repositories import SqlAuditRepository, SqlNotificationSink


class SchedulingService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.audit = SqlAuditRepository(db)
        self.notifier = NotificationDispatcher.with_sql_sink(SqlNotificationSink(db))
        self.uis = UisAdapter(db)

    def _notify_role(self, role: UserRole, subject: str, body: str, request_id: int | None) -> None:
        users = self.db.scalars(select(User).where(User.role == role.value, User.is_active)).all()
        for user in users:
            self.notifier.notify(
                NotificationEvent(
                    recipient_user_id=user.user_id,
                    request_id=request_id,
                    subject=subject,
                    body=body,
                )
            )

    def list_queue(
        self,
        urgent_only: bool = False,
        channel: str | None = None,
        campus: str | None = None,
    ) -> list[RoomRequest]:
        query = select(RoomRequest).where(
            RoomRequest.status.in_(
                {
                    RoomRequestStatus.PENDING_KHDT_INTAKE.value,
                    RoomRequestStatus.REVISION_REQUESTED.value,
                }
            )
        )
        if urgent_only:
            query = query.where(RoomRequest.is_urgent.is_(True))
        if channel:
            query = query.where(RoomRequest.channel == channel)
        if campus:
            query = query.where(RoomRequest.campus == campus)
        query = query.order_by(RoomRequest.is_urgent.desc(), RoomRequest.created_at.asc())
        return list(self.db.scalars(query).all())

    def check_slot_conflicts(
        self,
        req: RoomRequest,
        room_id: int | None = None,
        alloc_date: date | None = None,
        usage_shift: str | None = None,
        simulate_uis_timeout: bool = False,
    ) -> dict:
        target_date = alloc_date or req.usage_date
        target_shift = usage_shift or req.shift
        target_room_id = room_id or req.preferred_room_id

        conflicts: list[str] = []
        fallback_used = False
        last_synced = self.uis.get_last_synced_at()

        if target_room_id is not None:
            room = self.db.get(Room, target_room_id)
            if room is None:
                conflicts.append(f"Room #{target_room_id} does not exist.")
            else:
                if room.room_status == RoomStatus.UNDER_MAINTENANCE.value:
                    conflicts.append(
                        f"Room {room.room_name} is UNDER_MAINTENANCE and excluded (BR-10)."
                    )
                if room.capacity < req.min_capacity:
                    conflicts.append(
                        f"Room {room.room_name} capacity ({room.capacity}) is below requested "
                        f"minimum ({req.min_capacity})."
                    )
                uis_res = self.uis.check_room_slot(
                    room.room_id,
                    target_date,
                    target_shift,
                    simulate_timeout=simulate_uis_timeout,
                )
                last_synced = uis_res.last_synced_at
                fallback_used = uis_res.fallback_used
                if uis_res.course_code:
                    conflicts.append(
                        f"UIS {uis_res.schedule_type} clash on {room.room_name} "
                        f"({target_date} {target_shift}): {uis_res.course_code} (BR-04)."
                    )
                existing_alloc = self.db.scalar(
                    select(RoomAllocation).where(
                        RoomAllocation.active_slot_key
                        == make_active_slot_key(room.room_id, target_date, target_shift)
                    )
                )
                if existing_alloc is not None:
                    conflicts.append(
                        f"Internal RoomAllocation #{existing_alloc.allocation_id} already holds "
                        f"{room.room_name} on {target_date} {target_shift} (BR-04)."
                    )
        else:
            conflicts.append("No target room selected; choose one of the suggested free rooms.")

        alternatives = self._suggest_alternatives(req, target_date, target_shift)
        return {
            "has_conflict": bool(conflicts),
            "conflict_reasons": conflicts,
            "uis_last_synced_at": last_synced.isoformat() if last_synced else None,
            "uis_fallback_used": fallback_used,
            "suggested_alternatives": alternatives,
        }

    def _suggest_alternatives(
        self, req: RoomRequest, target_date: date, target_shift: str
    ) -> list[dict]:
        active_rooms = list(
            self.db.scalars(
                select(Room)
                .where(
                    Room.room_status == RoomStatus.ACTIVE.value,
                    Room.capacity >= req.min_capacity,
                )
                .order_by(Room.campus, Room.capacity)
            ).all()
        )
        suggestions: list[dict] = []
        # Priority 1: free rooms matching shift on same date
        for room in active_rooms:
            uis_res = self.uis.check_room_slot(room.room_id, target_date, target_shift)
            slot_key = make_active_slot_key(room.room_id, target_date, target_shift)
            taken = self.db.scalar(
                select(RoomAllocation.allocation_id).where(
                    RoomAllocation.active_slot_key == slot_key
                )
            )
            if not uis_res.course_code and taken is None:
                suggestions.append(
                    {
                        "room_id": room.room_id,
                        "campus": room.campus,
                        "room_name": room.room_name,
                        "room_type": room.room_type,
                        "capacity": room.capacity,
                        "alloc_date": target_date.isoformat(),
                        "usage_shift": target_shift,
                        "match_note": "Same shift alternative",
                    }
                )
        # Priority 2: adjacent shifts on same date if needed
        if len(suggestions) < 3:
            for sh in UsageShift:
                if sh.value == target_shift:
                    continue
                for room in active_rooms:
                    uis_res = self.uis.check_room_slot(room.room_id, target_date, sh.value)
                    slot_key = make_active_slot_key(room.room_id, target_date, sh.value)
                    taken = self.db.scalar(
                        select(RoomAllocation.allocation_id).where(
                            RoomAllocation.active_slot_key == slot_key
                        )
                    )
                    if not uis_res.course_code and taken is None:
                        suggestions.append(
                            {
                                "room_id": room.room_id,
                                "campus": room.campus,
                                "room_name": room.room_name,
                                "room_type": room.room_type,
                                "capacity": room.capacity,
                                "alloc_date": target_date.isoformat(),
                                "usage_shift": sh.value,
                                "match_note": "Adjacent shift alternative",
                            }
                        )
                    if len(suggestions) >= 6:
                        return suggestions
        return suggestions[:6]

    def allocate_room(
        self,
        request_id: int,
        actor: User,
        room_id: int,
        slots: list[tuple[date, str]] | None = None,
        simulate_uis_timeout: bool = False,
        ip_address: str | None = None,
    ) -> tuple[RoomRequest, list[RoomAllocation]]:
        req = self.db.get(RoomRequest, request_id)
        if req is None:
            raise NotFoundError(f"Request #{request_id} not found.")
        if req.status != RoomRequestStatus.PENDING_KHDT_INTAKE.value:
            raise ConflictError(
                f"Request must be in PENDING_KHDT_INTAKE to allocate (status={req.status})."
            )
        room = self.db.get(Room, room_id)
        if room is None:
            raise NotFoundError(f"Room #{room_id} not found.")
        if room.room_status == RoomStatus.UNDER_MAINTENANCE.value:
            raise ConflictError(
                f"Room {room.room_name} is Under Maintenance and cannot be allocated (BR-10)."
            )

        target_slots = slots or [
            (req.usage_date + timedelta(days=i), req.shift) for i in range(req.num_days)
        ]

        # Pre-check UIS & internal conflicts before acquiring DB unique locks
        for slot_date, slot_shift in target_slots:
            uis_res = self.uis.check_room_slot(
                room.room_id, slot_date, slot_shift, simulate_timeout=simulate_uis_timeout
            )
            if uis_res.course_code:
                alts = self._suggest_alternatives(req, slot_date, slot_shift)
                raise ConflictError(
                    f"UIS conflict on {room.room_name} ({slot_date} {slot_shift}): "
                    f"{uis_res.course_code} (BR-04, BR-05).",
                    details={"suggested_alternatives": alts},
                )

        created_allocs: list[RoomAllocation] = []
        old_status = req.status
        try:
            for slot_date, slot_shift in target_slots:
                alloc = RoomAllocation(
                    request_id=req.request_id,
                    room_id=room.room_id,
                    alloc_date=slot_date,
                    usage_shift=slot_shift,
                    alloc_status=AllocationStatus.CONFIRMED.value,
                    active_slot_key=make_active_slot_key(room.room_id, slot_date, slot_shift),
                    version=1,
                    published_to_web=True,
                )
                self.db.add(alloc)
                created_allocs.append(alloc)
            # Trigger UNIQUE(active_slot_key) check inside this transaction (NFR-02, TC-07)
            self.db.flush()

            req.status = RoomRequestStatus.ROOM_ALLOCATED.value
            req.decision_note = (
                f"Allocated {room.room_name} ({len(created_allocs)} shift(s)) "
                f"& published to Web (BR-06)."
            )
            self.audit.append(
                action="ROOM_ALLOCATED",
                actor_id=actor.user_id,
                request_id=req.request_id,
                old_status=old_status,
                new_status=req.status,
                details=(
                    f"Room={room.room_name}, slots="
                    f"{[(d.isoformat(), s) for d, s in target_slots]}, "
                    f"uis_fallback={simulate_uis_timeout}."
                ),
                ip_address=ip_address,
            )
            self.notifier.notify(
                NotificationEvent(
                    recipient_user_id=req.requester_id,
                    request_id=req.request_id,
                    subject=f"[{req.request_code}] Room Allocated: {room.room_name}",
                    body=(
                        f"Your booking is confirmed in {room.room_name} ({room.campus}) "
                        f"and published to the P. KHĐT-KT schedule."
                    ),
                )
            )
            self._notify_role(
                UserRole.CSVC_STAFF,
                f"[{req.request_code}] New Room Opening: {room.room_name}",
                f"Prepare {room.room_name} ({room.campus}) for {req.course_section_id}.",
                req.request_id,
            )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            alts = self._suggest_alternatives(req, target_slots[0][0], target_slots[0][1])
            raise ConflictError(
                f"Concurrent booking conflict: {room.room_name} is already allocated "
                "for the requested date/shift (atomic DB UNIQUE lock, NFR-02).",
                details={"suggested_alternatives": alts},
            ) from exc

        self.db.refresh(req)
        for alloc in created_allocs:
            self.db.refresh(alloc)
        return req, created_allocs

    def request_revision(
        self,
        request_id: int,
        actor: User,
        note: str,
        ip_address: str | None = None,
    ) -> RoomRequest:
        if not note or not note.strip():
            raise ValidationError("Revision instructions are required (BR-05).")
        req = self.db.get(RoomRequest, request_id)
        if req is None:
            raise NotFoundError(f"Request #{request_id} not found.")
        if req.status != RoomRequestStatus.PENDING_KHDT_INTAKE.value:
            raise ConflictError(f"Cannot request revision in status '{req.status}'.")

        old_status = req.status
        req.status = RoomRequestStatus.REVISION_REQUESTED.value
        req.decision_note = note.strip()
        self.audit.append(
            action="REVISION_REQUESTED",
            actor_id=actor.user_id,
            request_id=req.request_id,
            old_status=old_status,
            new_status=req.status,
            details=req.decision_note,
            ip_address=ip_address,
        )
        self.notifier.notify(
            NotificationEvent(
                recipient_user_id=req.requester_id,
                request_id=req.request_id,
                subject=f"[{req.request_code}] Revision / Reschedule Requested",
                body=f"P. KHĐT-KT requested revision: {req.decision_note}",
            )
        )
        self.db.commit()
        self.db.refresh(req)
        return req

    def reject_request(
        self,
        request_id: int,
        actor: User,
        note: str,
        ip_address: str | None = None,
    ) -> RoomRequest:
        if not note or not note.strip():
            raise ValidationError("Rejection reason is mandatory.")
        req = self.db.get(RoomRequest, request_id)
        if req is None:
            raise NotFoundError(f"Request #{request_id} not found.")
        if req.status != RoomRequestStatus.PENDING_KHDT_INTAKE.value:
            raise ConflictError(f"Cannot reject request in status '{req.status}'.")

        old_status = req.status
        req.status = RoomRequestStatus.NOT_APPROVED.value
        req.decision_note = note.strip()
        req.closed_at = utc_now()
        self.audit.append(
            action="REQUEST_NOT_APPROVED",
            actor_id=actor.user_id,
            request_id=req.request_id,
            old_status=old_status,
            new_status=req.status,
            details=req.decision_note,
            ip_address=ip_address,
        )
        self.notifier.notify(
            NotificationEvent(
                recipient_user_id=req.requester_id,
                request_id=req.request_id,
                subject=f"[{req.request_code}] Request Not Approved",
                body=f"No feasible room available. Reason: {req.decision_note}",
            )
        )
        self.db.commit()
        self.db.refresh(req)
        return req

    def swap_allocation(
        self,
        allocation_id: int,
        actor: User,
        new_room_id: int,
        reason: str,
        new_date: date | None = None,
        new_shift: str | None = None,
        ip_address: str | None = None,
    ) -> RoomAllocation:
        old_alloc = self.db.get(RoomAllocation, allocation_id)
        if old_alloc is None:
            raise NotFoundError(f"Allocation #{allocation_id} not found.")
        if old_alloc.alloc_status not in ACTIVE_ALLOCATION_STATUSES:
            raise ConflictError(f"Cannot swap inactive allocation ({old_alloc.alloc_status}).")
        new_room = self.db.get(Room, new_room_id)
        if new_room is None:
            raise NotFoundError(f"Replacement room #{new_room_id} not found.")
        if new_room.room_status == RoomStatus.UNDER_MAINTENANCE.value:
            raise ConflictError(
                f"Replacement room {new_room.room_name} is Under Maintenance (BR-10)."
            )

        target_date = new_date or old_alloc.alloc_date
        target_shift = new_shift or old_alloc.usage_shift
        uis_res = self.uis.check_room_slot(new_room.room_id, target_date, target_shift)
        if uis_res.course_code:
            raise ConflictError(
                f"Replacement room {new_room.room_name} clashes with UIS {uis_res.course_code}."
            )

        old_room = self.db.get(Room, old_alloc.room_id)
        req = self.db.get(RoomRequest, old_alloc.request_id)
        assert req is not None

        try:
            old_alloc.alloc_status = AllocationStatus.CANCELLED_REVOKED.value
            old_alloc.active_slot_key = None
            old_alloc.published_to_web = False
            old_alloc.handover_notes = f"Swapped out: {reason}"
            old_alloc.version += 1

            new_alloc = RoomAllocation(
                request_id=old_alloc.request_id,
                room_id=new_room.room_id,
                alloc_date=target_date,
                usage_shift=target_shift,
                alloc_status=AllocationStatus.CONFIRMED.value,
                active_slot_key=make_active_slot_key(new_room.room_id, target_date, target_shift),
                version=1,
                published_to_web=True,
                handover_notes=f"Swapped from {old_room.room_name if old_room else '?'}: {reason}",
            )
            self.db.add(new_alloc)
            self.db.flush()

            self.audit.append(
                action="ALLOCATION_SWAPPED",
                actor_id=actor.user_id,
                request_id=req.request_id,
                old_status=f"{old_room.room_name if old_room else '?'}",
                new_status=new_room.room_name,
                details=f"Swap reason: {reason} ({target_date} {target_shift}).",
                ip_address=ip_address,
            )
            msg = (
                f"Room allocation for {req.request_code} moved from "
                f"{old_room.room_name if old_room else 'old room'} to {new_room.room_name} "
                f"({target_date} {target_shift}). Reason: {reason}"
            )
            self.notifier.notify(
                NotificationEvent(
                    recipient_user_id=req.requester_id,
                    request_id=req.request_id,
                    subject=f"[{req.request_code}] Emergency Room Swap: {new_room.room_name}",
                    body=msg,
                )
            )
            self._notify_role(
                UserRole.CSVC_STAFF,
                f"[{req.request_code}] Swap Update: {new_room.room_name}",
                msg,
                req.request_id,
            )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(
                f"Replacement room {new_room.room_name} is already booked on "
                f"{target_date} {target_shift}."
            ) from exc

        self.db.refresh(new_alloc)
        return new_alloc

    def revoke_allocation(
        self,
        allocation_id: int,
        actor: User,
        reason: str,
        ip_address: str | None = None,
    ) -> RoomAllocation:
        alloc = self.db.get(RoomAllocation, allocation_id)
        if alloc is None:
            raise NotFoundError(f"Allocation #{allocation_id} not found.")
        if alloc.alloc_status not in ACTIVE_ALLOCATION_STATUSES:
            raise ConflictError(f"Allocation is already inactive ({alloc.alloc_status}).")

        old_status = alloc.alloc_status
        alloc.alloc_status = AllocationStatus.CANCELLED_REVOKED.value
        alloc.active_slot_key = None
        alloc.published_to_web = False
        alloc.handover_notes = f"Revoked: {reason}"
        alloc.version += 1

        req = self.db.get(RoomRequest, alloc.request_id)
        assert req is not None
        remaining = [a for a in req.allocations if a.alloc_status in ACTIVE_ALLOCATION_STATUSES]
        if not remaining:
            req.status = RoomRequestStatus.CANCELLED_REVOKED.value
            req.decision_note = reason
            req.closed_at = utc_now()

        self.audit.append(
            action="ALLOCATION_REVOKED",
            actor_id=actor.user_id,
            request_id=req.request_id,
            old_status=old_status,
            new_status=alloc.alloc_status,
            details=reason,
            ip_address=ip_address,
        )
        self.notifier.notify(
            NotificationEvent(
                recipient_user_id=req.requester_id,
                request_id=req.request_id,
                subject=f"[{req.request_code}] Allocation Revoked",
                body=f"Your room allocation was revoked. Reason: {reason}",
            )
        )
        self.db.commit()
        self.db.refresh(alloc)
        return alloc

    def expire_stale_requests(self, actor: User, as_of: date | None = None) -> list[RoomRequest]:
        cutoff = as_of or date.today()
        stale = list(
            self.db.scalars(
                select(RoomRequest).where(
                    RoomRequest.status.in_(
                        {
                            RoomRequestStatus.PENDING_UNIT_APPROVAL.value,
                            RoomRequestStatus.PENDING_KHDT_INTAKE.value,
                            RoomRequestStatus.REVISION_REQUESTED.value,
                        }
                    ),
                    RoomRequest.usage_date < cutoff,
                )
            ).all()
        )
        for req in stale:
            old_status = req.status
            req.status = RoomRequestStatus.EXPIRED.value
            req.closed_at = utc_now()
            self.audit.append(
                action="REQUEST_EXPIRED",
                actor_id=actor.user_id,
                request_id=req.request_id,
                old_status=old_status,
                new_status=req.status,
                details=f"Usage date {req.usage_date} passed cutoff {cutoff}.",
            )
        self.db.commit()
        return stale

    def list_active_allocations(self) -> list[RoomAllocation]:
        return list(
            self.db.scalars(
                select(RoomAllocation)
                .where(RoomAllocation.alloc_status.in_(ACTIVE_ALLOCATION_STATUSES))
                .order_by(RoomAllocation.alloc_date.asc(), RoomAllocation.usage_shift.asc())
            ).all()
        )
