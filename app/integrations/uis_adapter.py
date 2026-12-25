"""Adapter Pattern isolating UIS Academic System timetable integration (UC-18, NFR-07)."""

from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import UisSchedule


@dataclass(frozen=True)
class UisConflictCheckResult:
    course_code: str | None
    schedule_type: str | None
    last_synced_at: datetime | None
    fallback_used: bool


class UisAdapter:
    """Reads authoritative UIS schedule snapshot without modifying core UIS source data."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_last_synced_at(self) -> datetime | None:
        return self.db.scalar(select(func.max(UisSchedule.synced_at)))

    def check_room_slot(
        self,
        room_id: int,
        target_date: date,
        usage_shift: str,
        simulate_timeout: bool = False,
    ) -> UisConflictCheckResult:
        last_synced = self.get_last_synced_at()
        row = self.db.scalar(
            select(UisSchedule).where(
                UisSchedule.room_id == room_id,
                UisSchedule.schedule_date == target_date,
                UisSchedule.usage_shift == usage_shift,
            )
        )
        # Table 4.6 Exception Flow E2: on UIS timeout, fall back to cached snapshot
        # stamped with last_synced_at and prompt officer verification.
        return UisConflictCheckResult(
            course_code=row.course_code if row else None,
            schedule_type=row.schedule_type if row else None,
            last_synced_at=last_synced,
            fallback_used=simulate_timeout,
        )
