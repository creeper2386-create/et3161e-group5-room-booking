import json

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.api.schemas import CreateRoomIn, CreateUnitIn, CreateUserIn, UpdateRulesIn, UserOut
from app.db.database import get_db
from app.db.models import User
from app.domain.enums import UserRole
from app.services.admin_service import AdminService

router = APIRouter(prefix="/api/admin", tags=["System Administration (UC-02, UC-03)"])


@router.get("/rooms")
def list_rooms(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    rooms = AdminService(db).list_rooms()
    return [
        {
            "room_id": r.room_id,
            "campus": r.campus,
            "room_name": r.room_name,
            "room_type": r.room_type,
            "capacity": r.capacity,
            "equipment": json.loads(r.equipment_json) if r.equipment_json else [],
            "room_status": r.room_status,
        }
        for r in rooms
    ]


@router.post("/rooms", status_code=status.HTTP_201_CREATED)
def create_room(
    payload: CreateRoomIn,
    user: User = Depends(require_roles(UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    r = AdminService(db).create_room(user, **payload.model_dump())
    return {
        "room_id": r.room_id,
        "campus": r.campus,
        "room_name": r.room_name,
        "room_type": r.room_type,
        "capacity": r.capacity,
        "room_status": r.room_status,
    }


@router.get("/units")
def list_units(
    _user: User = Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.KHDT_KT_OFFICER)),
    db: Session = Depends(get_db),
) -> list[dict]:
    return [
        {
            "unit_id": u.unit_id,
            "unit_code": u.unit_code,
            "unit_name": u.unit_name,
            "unit_type": u.unit_type,
            "leader_email": u.leader_email,
        }
        for u in AdminService(db).list_units()
    ]


@router.post("/units", status_code=status.HTTP_201_CREATED)
def create_unit(
    payload: CreateUnitIn,
    user: User = Depends(require_roles(UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    u = AdminService(db).create_unit(user, **payload.model_dump())
    return {"unit_id": u.unit_id, "unit_code": u.unit_code, "unit_name": u.unit_name}


@router.get("/users", response_model=list[UserOut])
def list_users(
    _user: User = Depends(require_roles(UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
) -> list[UserOut]:
    return [UserOut.model_validate(u) for u in AdminService(db).list_users()]


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: CreateUserIn,
    user: User = Depends(require_roles(UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
) -> UserOut:
    return UserOut.model_validate(AdminService(db).create_user(user, **payload.model_dump()))


@router.get("/rules")
def get_rules(
    _user: User = Depends(require_roles(UserRole.SYSTEM_ADMIN, UserRole.KHDT_KT_OFFICER)),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    return AdminService(db).get_rules()


@router.put("/rules")
def update_rules(
    payload: UpdateRulesIn,
    user: User = Depends(require_roles(UserRole.SYSTEM_ADMIN)),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    return AdminService(db).update_rules(user, payload.updates)
