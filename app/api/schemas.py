from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    user_id: int
    username: str
    full_name: str
    ueh_email: str
    phone: str
    role: str
    unit_id: int
    unit_name: str | None = None
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class CreateRequestIn(BaseModel):
    channel: str
    course_section_id: str = ""
    num_days: int = Field(default=1)
    usage_date: date
    shift: str
    room_type: str = "LECTURE_HALL"
    min_capacity: int = Field(default=30, ge=1)
    campus: str = "CS-B"
    preferred_room_id: int | None = None
    reason: str
    missed_date: date | None = None
    missed_shift: str | None = None
    missed_reason: str | None = None


class UpdateRequestIn(BaseModel):
    usage_date: date | None = None
    shift: str | None = None
    num_days: int | None = None
    course_section_id: str | None = None
    reason: str | None = None
    missed_date: date | None = None
    missed_shift: str | None = None
    missed_reason: str | None = None


class CancelRequestIn(BaseModel):
    reason: str = "Cancelled by requester"


class CloneRequestIn(BaseModel):
    new_usage_date: date
    new_shift: str | None = None


class RoomRequestOut(BaseModel):
    request_id: int
    request_code: str
    channel: str
    requester_id: int
    unit_id: int
    annual_plan_id: int | None
    course_section_id: str
    num_days: int
    usage_date: date
    shift: str
    room_type: str
    min_capacity: int
    campus: str
    preferred_room_id: int | None
    reason: str
    missed_date: date | None
    missed_shift: str | None
    missed_reason: str | None
    is_urgent: bool
    urgent_officer_contact: str | None
    status: str
    decision_note: str | None
    created_at: datetime
    closed_at: datetime | None
    archive_id: int | None

    model_config = ConfigDict(from_attributes=True)


class AnnualPlanItemIn(BaseModel):
    course_section_id: str
    usage_date: date
    shift: str
    num_days: int = 1
    room_type: str = "COMPUTER_LAB"
    min_capacity: int = 30
    campus: str = "CS-B"
    reason: str = "Annual planned session (QT.13.01)"


class CreateAnnualPlanIn(BaseModel):
    academic_year: int
    title: str
    items: list[AnnualPlanItemIn]
    submitted_at: datetime | None = None
    overdue_justification: str | None = None


class AnnualPlanOut(BaseModel):
    plan_id: int
    plan_code: str
    academic_year: int
    form_code_qt13: str
    unit_id: int
    requester_id: int
    title: str
    items_json: str
    submitted_at: datetime
    is_overdue_dec: bool
    overdue_justification: str | None
    approval_status: str
    rejection_reason: str | None

    model_config = ConfigDict(from_attributes=True)


class ApprovalDecisionIn(BaseModel):
    decision: str
    reason: str = ""
    overdue_justification: str | None = None


class ConflictCheckIn(BaseModel):
    room_id: int | None = None
    alloc_date: date | None = None
    usage_shift: str | None = None
    simulate_uis_timeout: bool = False


class SlotIn(BaseModel):
    alloc_date: date
    usage_shift: str


class AllocateRoomIn(BaseModel):
    room_id: int
    slots: list[SlotIn] | None = None
    simulate_uis_timeout: bool = False


class OfficerNoteIn(BaseModel):
    note: str


class SwapAllocationIn(BaseModel):
    new_room_id: int
    reason: str
    new_date: date | None = None
    new_shift: str | None = None


class RevokeAllocationIn(BaseModel):
    reason: str


class AllocationOut(BaseModel):
    allocation_id: int
    request_id: int
    room_id: int
    alloc_date: date
    usage_shift: str
    alloc_status: str
    published_to_web: bool
    check_in_time: datetime | None
    handover_time: datetime | None
    handover_notes: str | None
    version: int
    room_name: str | None = None
    campus: str | None = None
    request_code: str | None = None
    course_section_id: str | None = None
    shift_label: str | None = None

    model_config = ConfigDict(from_attributes=True)


class UisScheduleItemIn(BaseModel):
    room_id: int
    schedule_date: date
    usage_shift: str
    course_code: str
    schedule_type: str = "LECTURE"


class UisSyncIn(BaseModel):
    items: list[UisScheduleItemIn]


class CheckInIn(BaseModel):
    check_in_at: datetime | None = None
    enforce_window: bool = False


class CompleteHandoverIn(BaseModel):
    notes: str = "Room & hardware returned in good condition."
    report_fault: bool = False


class NoShowIn(BaseModel):
    evaluated_at: datetime | None = None
    enforce_grace: bool = False


class MaintenanceIn(BaseModel):
    room_status: str
    reason: str = ""


class SealArchiveIn(BaseModel):
    request_ids: list[int] | None = None


class ArchiveOut(BaseModel):
    archive_id: int
    archive_code: str
    retention_years: int
    closed_at: datetime
    retain_until: datetime
    storage_location: str
    archive_status: str
    dossier_snapshot_json: str

    model_config = ConfigDict(from_attributes=True)


class AuditLogOut(BaseModel):
    log_id: int
    request_id: int | None
    actor_id: int | None
    action: str
    old_status: str | None
    new_status: str | None
    details: str
    ip_address: str | None
    timestamp: datetime

    model_config = ConfigDict(from_attributes=True)


class NotificationOut(BaseModel):
    notif_id: int
    request_id: int | None
    channel: str
    subject: str
    body: str
    delivery_status: str
    is_read: bool
    sent_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CreateRoomIn(BaseModel):
    campus: str
    room_name: str
    room_type: str
    capacity: int = Field(ge=1)
    equipment: list[str] = Field(default_factory=list)


class CreateUnitIn(BaseModel):
    unit_code: str
    unit_name: str
    unit_type: str
    leader_email: str


class CreateUserIn(BaseModel):
    username: str
    full_name: str
    ueh_email: str
    phone: str = ""
    password: str
    role: str
    unit_id: int


class UpdateRulesIn(BaseModel):
    updates: dict[str, str]
