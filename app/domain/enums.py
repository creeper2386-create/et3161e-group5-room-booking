from datetime import time
from enum import StrEnum


class UserRole(StrEnum):
    LECTURER_STAFF = "LECTURER_STAFF"
    STUDENT_CLUB = "STUDENT_CLUB"
    UNIT_LEADER = "UNIT_LEADER"
    YOUTH_UNION = "YOUTH_UNION"
    KHDT_KT_OFFICER = "KHDT_KT_OFFICER"
    CSVC_STAFF = "CSVC_STAFF"
    SYSTEM_ADMIN = "SYSTEM_ADMIN"


class RequestChannel(StrEnum):
    ONLINE_MAKEUP = "ONLINE_MAKEUP"
    ONLINE_EVENT = "ONLINE_EVENT"
    ANNUAL_PLAN_QT1301 = "ANNUAL_PLAN_QT1301"
    CLUB_YOUTH_UNION = "CLUB_YOUTH_UNION"


class RoomType(StrEnum):
    LECTURE_HALL = "LECTURE_HALL"
    COMPUTER_LAB = "COMPUTER_LAB"
    SEMINAR_ROOM = "SEMINAR_ROOM"


class RoomStatus(StrEnum):
    ACTIVE = "ACTIVE"
    UNDER_MAINTENANCE = "UNDER_MAINTENANCE"


class UsageShift(StrEnum):
    SHIFT_1 = "SHIFT_1"  # 07:00 - 09:30
    SHIFT_2 = "SHIFT_2"  # 09:40 - 12:10
    SHIFT_3 = "SHIFT_3"  # 13:00 - 15:30
    SHIFT_4 = "SHIFT_4"  # 15:40 - 18:10
    SHIFT_5 = "SHIFT_5"  # 18:20 - 20:50


SHIFT_TIME_WINDOWS: dict[UsageShift, tuple[time, time, str]] = {
    UsageShift.SHIFT_1: (time(7, 0), time(9, 30), "07:00–09:30"),
    UsageShift.SHIFT_2: (time(9, 40), time(12, 10), "09:40–12:10"),
    UsageShift.SHIFT_3: (time(13, 0), time(15, 30), "13:00–15:30"),
    UsageShift.SHIFT_4: (time(15, 40), time(18, 10), "15:40–18:10"),
    UsageShift.SHIFT_5: (time(18, 20), time(20, 50), "18:20–20:50"),
}


def shift_start_time(shift: UsageShift | str) -> time:
    key = UsageShift(shift)
    return SHIFT_TIME_WINDOWS[key][0]


def shift_label(shift: UsageShift | str) -> str:
    key = UsageShift(shift)
    return SHIFT_TIME_WINDOWS[key][2]


class RoomRequestStatus(StrEnum):
    PENDING_UNIT_APPROVAL = "PENDING_UNIT_APPROVAL"
    PENDING_KHDT_INTAKE = "PENDING_KHDT_INTAKE"
    REVISION_REQUESTED = "REVISION_REQUESTED"
    UNIT_REJECTED = "UNIT_REJECTED"
    NOT_APPROVED = "NOT_APPROVED"
    ROOM_ALLOCATED = "ROOM_ALLOCATED"
    CANCELLED_REVOKED = "CANCELLED_REVOKED"
    NO_SHOW = "NO_SHOW"
    EXPIRED = "EXPIRED"
    COMPLETED = "COMPLETED"
    ARCHIVED = "ARCHIVED"


class AllocationStatus(StrEnum):
    CONFIRMED = "CONFIRMED"
    READY_FOR_HANDOVER = "READY_FOR_HANDOVER"
    IN_USE = "IN_USE"
    COMPLETED = "COMPLETED"
    NO_SHOW_RELEASED = "NO_SHOW_RELEASED"
    CANCELLED_REVOKED = "CANCELLED_REVOKED"


ACTIVE_ALLOCATION_STATUSES: frozenset[str] = frozenset(
    {
        AllocationStatus.CONFIRMED.value,
        AllocationStatus.READY_FOR_HANDOVER.value,
        AllocationStatus.IN_USE.value,
    }
)

CLOSABLE_REQUEST_STATUSES: frozenset[str] = frozenset(
    {
        RoomRequestStatus.COMPLETED.value,
        RoomRequestStatus.NO_SHOW.value,
        RoomRequestStatus.CANCELLED_REVOKED.value,
        RoomRequestStatus.NOT_APPROVED.value,
        RoomRequestStatus.UNIT_REJECTED.value,
        RoomRequestStatus.EXPIRED.value,
    }
)


class AnnualPlanStatus(StrEnum):
    PENDING_UNIT_APPROVAL = "PENDING_UNIT_APPROVAL"
    UNIT_APPROVED = "UNIT_APPROVED"
    UNIT_REJECTED = "UNIT_REJECTED"
    RECONCILED = "RECONCILED"


class NotificationChannel(StrEnum):
    UEH_EMAIL = "UEH_EMAIL"
    PORTAL = "PORTAL"
