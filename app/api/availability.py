from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.services.availability_service import AvailabilityService

router = APIRouter(prefix="/api/availability", tags=["Availability Matrix (UC-04)"])


@router.get("")
def search_availability(
    usage_date: date = Query(...),
    campus: str | None = Query(default=None),
    shift: str | None = Query(default=None),
    room_type: str | None = Query(default=None),
    min_capacity: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
) -> list[dict]:
    return AvailabilityService(db).search_availability(
        usage_date=usage_date,
        campus=campus,
        shift=shift,
        room_type=room_type,
        min_capacity=min_capacity,
    )
