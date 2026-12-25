"""UIS timetable sync & public Website publishing service (UC-18, BR-06, NFR-07)."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import utc_now
from app.db.models import Room, RoomAllocation, RoomRequest, UisSchedule, User
from app.domain.enums import ACTIVE_ALLOCATION_STATUSES, shift_label
from app.domain.exceptions import NotFoundError
from app.repositories.sql_repositories import SqlAuditRepository


class UisSyncService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.audit = SqlAuditRepository(db)

    def sync_batch(
        self, items: list[dict], actor: User, ip_address: str | None = None
    ) -> dict:
        now = utc_now()
        inserted = 0
        updated = 0
        impacted_allocations: list[int] = []

        for item in items:
            room = self.db.get(Room, int(item["room_id"]))
            if room is None:
                raise NotFoundError(f"Room #{item['room_id']} not found during UIS sync.")
            sched_date = (
                item["schedule_date"]
                if isinstance(item["schedule_date"], date)
                else date.fromisoformat(item["schedule_date"])
            )
            shift = item["usage_shift"]
            existing = self.db.scalar(
                select(UisSchedule).where(
                    UisSchedule.room_id == room.room_id,
                    UisSchedule.schedule_date == sched_date,
                    UisSchedule.usage_shift == shift,
                )
            )
            if existing is None:
                self.db.add(
                    UisSchedule(
                        campus=room.campus,
                        room_id=room.room_id,
                        schedule_date=sched_date,
                        usage_shift=shift,
                        course_code=item["course_code"],
                        schedule_type=item.get("schedule_type", "LECTURE"),
                        synced_at=now,
                    )
                )
                inserted += 1
            else:
                existing.course_code = item["course_code"]
                existing.schedule_type = item.get("schedule_type", existing.schedule_type)
                existing.synced_at = now
                updated += 1

            # Flag any existing internal allocation now colliding with authoritative UIS update
            clash = self.db.scalar(
                select(RoomAllocation).where(
                    RoomAllocation.room_id == room.room_id,
                    RoomAllocation.alloc_date == sched_date,
                    RoomAllocation.usage_shift == shift,
                    RoomAllocation.alloc_status.in_(ACTIVE_ALLOCATION_STATUSES),
                )
            )
            if clash is not None:
                impacted_allocations.append(clash.allocation_id)

        self.audit.append(
            action="UIS_SYNC_COMPLETED",
            actor_id=actor.user_id,
            details=(
                f"Synced UIS batch: inserted={inserted}, updated={updated}, "
                f"impacted_allocations={impacted_allocations}."
            ),
            ip_address=ip_address,
        )
        self.db.commit()
        return {
            "inserted": inserted,
            "updated": updated,
            "impacted_allocation_ids": impacted_allocations,
            "synced_at": now.isoformat(),
        }

    def get_public_schedule(
        self, target_date: date | None = None, campus: str | None = None
    ) -> list[dict]:
        """Return ONLY formally approved allocations published to the Website (BR-06)."""
        query = (
            select(RoomAllocation, Room, RoomRequest)
            .join(Room, RoomAllocation.room_id == Room.room_id)
            .join(RoomRequest, RoomAllocation.request_id == RoomRequest.request_id)
            .where(
                RoomAllocation.published_to_web.is_(True),
                RoomAllocation.alloc_status.in_(ACTIVE_ALLOCATION_STATUSES),
            )
            .order_by(RoomAllocation.alloc_date.asc(), RoomAllocation.usage_shift.asc())
        )
        if target_date:
            query = query.where(RoomAllocation.alloc_date == target_date)
        if campus:
            query = query.where(Room.campus == campus)

        rows = self.db.execute(query).all()
        return [
            {
                "allocation_id": alloc.allocation_id,
                "request_code": req.request_code,
                "course_section_id": req.course_section_id,
                "campus": room.campus,
                "room_name": room.room_name,
                "room_type": room.room_type,
                "alloc_date": alloc.alloc_date.isoformat(),
                "usage_shift": alloc.usage_shift,
                "shift_label": shift_label(alloc.usage_shift),
                "alloc_status": alloc.alloc_status,
            }
            for alloc, room, req in rows
        ]
