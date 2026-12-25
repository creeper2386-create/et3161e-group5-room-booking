"""System administration service: master data & configurable BR parameters (UC-02, UC-03)."""

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.models import Room, Unit, User
from app.domain.exceptions import ConflictError, NotFoundError
from app.repositories.sql_repositories import SqlAuditRepository, SqlConfigRepository


class AdminService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.configs = SqlConfigRepository(db)
        self.audit = SqlAuditRepository(db)

    def list_rooms(self) -> list[Room]:
        return list(self.db.scalars(select(Room).order_by(Room.campus, Room.room_name)).all())

    def create_room(
        self,
        actor: User,
        *,
        campus: str,
        room_name: str,
        room_type: str,
        capacity: int,
        equipment: list[str],
    ) -> Room:
        existing = self.db.scalar(
            select(Room).where(Room.campus == campus, Room.room_name == room_name)
        )
        if existing is not None:
            raise ConflictError(f"Room {campus}/{room_name} already exists.")
        room = Room(
            campus=campus,
            room_name=room_name,
            room_type=room_type,
            capacity=capacity,
            equipment_json=json.dumps(equipment, ensure_ascii=False),
        )
        self.db.add(room)
        self.db.flush()
        self.audit.append(
            action="ROOM_CREATED",
            actor_id=actor.user_id,
            details=f"Created room {campus}/{room_name} ({capacity} seats).",
        )
        self.db.commit()
        self.db.refresh(room)
        return room

    def list_units(self) -> list[Unit]:
        return list(self.db.scalars(select(Unit).order_by(Unit.unit_code)).all())

    def create_unit(
        self, actor: User, *, unit_code: str, unit_name: str, unit_type: str, leader_email: str
    ) -> Unit:
        if self.db.scalar(select(Unit).where(Unit.unit_code == unit_code)) is not None:
            raise ConflictError(f"Unit code '{unit_code}' already exists.")
        unit = Unit(
            unit_code=unit_code,
            unit_name=unit_name,
            unit_type=unit_type,
            leader_email=leader_email,
        )
        self.db.add(unit)
        self.db.flush()
        self.audit.append(
            action="UNIT_CREATED",
            actor_id=actor.user_id,
            details=f"Created unit {unit_code} – {unit_name}.",
        )
        self.db.commit()
        self.db.refresh(unit)
        return unit

    def list_users(self) -> list[User]:
        return list(self.db.scalars(select(User).order_by(User.user_id)).all())

    def create_user(
        self,
        actor: User,
        *,
        username: str,
        full_name: str,
        ueh_email: str,
        phone: str,
        password: str,
        role: str,
        unit_id: int,
    ) -> User:
        if self.db.get(Unit, unit_id) is None:
            raise NotFoundError(f"Unit #{unit_id} not found.")
        if self.db.scalar(select(User).where(User.username == username)) is not None:
            raise ConflictError(f"Username '{username}' already exists.")
        user = User(
            username=username,
            full_name=full_name,
            ueh_email=ueh_email,
            phone=phone,
            password_hash=hash_password(password),
            role=role,
            unit_id=unit_id,
            is_active=True,
        )
        self.db.add(user)
        self.db.flush()
        self.audit.append(
            action="USER_CREATED",
            actor_id=actor.user_id,
            details=f"Created user '{username}' with role={role}.",
        )
        self.db.commit()
        self.db.refresh(user)
        return user

    def get_rules(self) -> dict[str, str]:
        return self.configs.get_all_kv()

    def update_rules(self, actor: User, updates: dict[str, str]) -> dict[str, str]:
        for key, value in updates.items():
            self.configs.set_kv(key, str(value), updated_by=actor.user_id)
        self.audit.append(
            action="BUSINESS_RULES_UPDATED",
            actor_id=actor.user_id,
            details=f"Updated configurable rules (UC-03): {updates}.",
        )
        self.db.commit()
        return self.configs.get_all_kv()
