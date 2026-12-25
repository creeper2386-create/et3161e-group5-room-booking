"""3NF Relational Schema mapping all 9 Domain Classes (Midterm Sec. 5.1) + UIS & Config."""

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.security import utc_now
from app.db.database import Base
from app.domain.enums import (
    AllocationStatus,
    AnnualPlanStatus,
    RoomRequestStatus,
    RoomStatus,
)


def make_active_slot_key(room_id: int, alloc_date: date, usage_shift: str) -> str:
    """Composite key enforcing BR-04 zero double-booking across SQLite & PostgreSQL."""
    return f"{room_id}|{alloc_date.isoformat()}|{usage_shift}"


class Unit(Base):
    __tablename__ = "units"

    unit_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    unit_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    unit_name: Mapped[str] = mapped_column(String(160), nullable=False)
    unit_type: Mapped[str] = mapped_column(String(48), nullable=False)
    leader_email: Mapped[str] = mapped_column(String(160), nullable=False)

    users: Mapped[list["User"]] = relationship(back_populates="unit")


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    ueh_email: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    role: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    unit_id: Mapped[int] = mapped_column(ForeignKey("units.unit_id"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    unit: Mapped["Unit"] = relationship(back_populates="users")


class Room(Base):
    __tablename__ = "rooms"
    __table_args__ = (
        UniqueConstraint("campus", "room_name", name="uq_room_campus_name"),
        CheckConstraint("capacity > 0", name="ck_room_capacity_positive"),
    )

    room_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campus: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    room_name: Mapped[str] = mapped_column(String(48), nullable=False)
    room_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    equipment_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    room_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=RoomStatus.ACTIVE.value
    )


class ArchiveRecord(Base):
    __tablename__ = "archive_records"
    __table_args__ = (CheckConstraint("retention_years >= 1", name="ck_archive_retention_ge_1"),)

    archive_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    archive_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    retention_years: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    closed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
    retain_until: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    storage_location: Mapped[str] = mapped_column(String(200), nullable=False)
    archive_status: Mapped[str] = mapped_column(String(32), nullable=False, default="SEALED")
    dossier_snapshot_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False)


class AnnualPlan(Base):
    __tablename__ = "annual_plans"

    plan_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plan_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    academic_year: Mapped[int] = mapped_column(Integer, nullable=False)
    form_code_qt13: Mapped[str] = mapped_column(
        String(32), nullable=False, default="KHĐTKT.QT.13.01"
    )
    unit_id: Mapped[int] = mapped_column(ForeignKey("units.unit_id"), nullable=False)
    requester_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    items_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    submitted_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
    is_overdue_dec: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    overdue_justification: Mapped[str | None] = mapped_column(Text, nullable=True)
    approval_status: Mapped[str] = mapped_column(
        String(40), nullable=False, default=AnnualPlanStatus.PENDING_UNIT_APPROVAL.value
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class RoomRequest(Base):
    __tablename__ = "room_requests"
    __table_args__ = (
        CheckConstraint("num_days >= 1", name="ck_request_num_days_positive"),
        Index("ix_room_requests_status_urgent", "status", "is_urgent"),
    )

    request_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    channel: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    requester_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False)
    unit_id: Mapped[int] = mapped_column(ForeignKey("units.unit_id"), nullable=False)
    annual_plan_id: Mapped[int | None] = mapped_column(
        ForeignKey("annual_plans.plan_id"), nullable=True
    )
    course_section_id: Mapped[str] = mapped_column(String(120), nullable=False)
    num_days: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    usage_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    shift: Mapped[str] = mapped_column(String(24), nullable=False)
    room_type: Mapped[str] = mapped_column(String(32), nullable=False)
    min_capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    campus: Mapped[str] = mapped_column(String(24), nullable=False)
    preferred_room_id: Mapped[int | None] = mapped_column(
        ForeignKey("rooms.room_id"), nullable=True
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    missed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    missed_shift: Mapped[str | None] = mapped_column(String(24), nullable=True)
    missed_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_urgent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    urgent_officer_contact: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(40), nullable=False, default=RoomRequestStatus.PENDING_KHDT_INTAKE.value
    )
    decision_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    archive_id: Mapped[int | None] = mapped_column(
        ForeignKey("archive_records.archive_id"), nullable=True
    )

    allocations: Mapped[list["RoomAllocation"]] = relationship(
        back_populates="request", cascade="all, delete-orphan"
    )


class RoomAllocation(Base):
    __tablename__ = "room_allocations"
    __table_args__ = (
        Index("ix_alloc_date_shift", "alloc_date", "usage_shift"),
        Index("ix_alloc_request_id", "request_id"),
    )

    allocation_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[int] = mapped_column(
        ForeignKey("room_requests.request_id"), nullable=False
    )
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.room_id"), nullable=False)
    alloc_date: Mapped[date] = mapped_column(Date, nullable=False)
    usage_shift: Mapped[str] = mapped_column(String(24), nullable=False)
    uis_sync_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    alloc_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=AllocationStatus.CONFIRMED.value
    )
    # Populated ONLY while status in (CONFIRMED, READY_FOR_HANDOVER, IN_USE).
    # Cleared to NULL on COMPLETED / NO_SHOW_RELEASED / CANCELLED_REVOKED so freed
    # slots can be safely re-allocated while keeping atomic race-condition protection.
    active_slot_key: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    check_in_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    handover_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    handover_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_to_web: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)

    request: Mapped["RoomRequest"] = relationship(back_populates="allocations")
    room: Mapped["Room"] = relationship()


class UisSchedule(Base):
    __tablename__ = "uis_schedules"
    __table_args__ = (
        UniqueConstraint("room_id", "schedule_date", "usage_shift", name="uq_uis_room_date_shift"),
    )

    uis_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campus: Mapped[str] = mapped_column(String(24), nullable=False)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.room_id"), nullable=False)
    schedule_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    usage_shift: Mapped[str] = mapped_column(String(24), nullable=False)
    course_code: Mapped[str] = mapped_column(String(80), nullable=False)
    schedule_type: Mapped[str] = mapped_column(String(32), nullable=False, default="LECTURE")
    synced_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    log_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[int | None] = mapped_column(
        ForeignKey("room_requests.request_id"), nullable=True, index=True
    )
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"), nullable=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    old_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    new_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    details: Mapped[str] = mapped_column(Text, nullable=False, default="")
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)


class Notification(Base):
    __tablename__ = "notifications"

    notif_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False, index=True)
    request_id: Mapped[int | None] = mapped_column(
        ForeignKey("room_requests.request_id"), nullable=True
    )
    channel: Mapped[str] = mapped_column(String(24), nullable=False)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    delivery_status: Mapped[str] = mapped_column(String(24), nullable=False, default="SENT")
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sent_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)


class SystemConfig(Base):
    __tablename__ = "system_configs"

    config_key: Mapped[str] = mapped_column(String(80), primary_key=True)
    config_value: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )
