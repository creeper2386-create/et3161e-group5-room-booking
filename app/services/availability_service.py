"""Real-time classroom & computer lab availability matrix (UC-04, FR-02, BR-10)."""

import json
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Room, RoomAllocation, UisSchedule
from app.domain.enums import ACTIVE_ALLOCATION_STATUSES, RoomStatus, UsageShift, shift_label


class AvailabilityService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def search_availability(
        self,
        usage_date: date,
        campus: str | None = None,
        shift: str | None = None,
        room_type: str | None = None,
        min_capacity: int | None = None,
    ) -> list[dict]:
        query = select(Room).order_by(Room.campus, Room.room_name)
        if campus:
            query = query.where(Room.campus == campus)
        if room_type:
            query = query.where(Room.room_type == room_type)
        if min_capacity:
            query = query.where(Room.capacity >= min_capacity)
        rooms = list(self.db.scalars(query).all())

        target_shifts = [shift] if shift else [s.value for s in UsageShift]

        uis_rows = self.db.scalars(
            select(UisSchedule).where(UisSchedule.schedule_date == usage_date)
        ).all()
        uis_map = {(r.room_id, r.usage_shift): r.course_code for r in uis_rows}

        alloc_rows = self.db.scalars(
            select(RoomAllocation).where(
                RoomAllocation.alloc_date == usage_date,
                RoomAllocation.alloc_status.in_(ACTIVE_ALLOCATION_STATUSES),
            )
        ).all()
        alloc_map = {(a.room_id, a.usage_shift): a for a in alloc_rows}

        results: list[dict] = []
        for room in rooms:
            equipment = json.loads(room.equipment_json) if room.equipment_json else []
            slots = []
            for sh in target_shifts:
                if room.room_status == RoomStatus.UNDER_MAINTENANCE.value:
                    status = "UNDER_MAINTENANCE"
                    detail = "Locked for maintenance (BR-10)"
                elif (room.room_id, sh) in uis_map:
                    status = "BOOKED_UIS"
                    detail = f"UIS Core: {uis_map[(room.room_id, sh)]}"
                elif (room.room_id, sh) in alloc_map:
                    alloc = alloc_map[(room.room_id, sh)]
                    status = "BOOKED_INTERNAL"
                    detail = f"Allocated ({alloc.alloc_status}) Req#{alloc.request_id}"
                else:
                    status = "FREE"
                    detail = "Available for booking"
                slots.append(
                    {
                        "shift": sh,
                        "shift_label": shift_label(sh),
                        "status": status,
                        "detail": detail,
                    }
                )
            results.append(
                {
                    "room_id": room.room_id,
                    "campus": room.campus,
                    "room_name": room.room_name,
                    "room_type": room.room_type,
                    "capacity": room.capacity,
                    "equipment": equipment,
                    "room_status": room.room_status,
                    "slots": slots,
                }
            )
        return results
