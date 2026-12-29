"""Idempotent seed data for demonstration & testing."""

import json
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password, utc_now
from app.db.models import (
    AuditLog,
    Room,
    RoomAllocation,
    RoomRequest,
    SystemConfig,
    UisSchedule,
    Unit,
    User,
    make_active_slot_key,
)
from app.domain.enums import (
    AllocationStatus,
    RequestChannel,
    RoomRequestStatus,
    RoomStatus,
    RoomType,
    UsageShift,
    UserRole,
)

DEMO_PASSWORD = "Demo@1234"


def seed_database(db: Session) -> None:
    """Populate reference units, 7 demo roles, 6 rooms, rule configs, and sample UIS slots."""
    if db.scalar(select(Unit.unit_id).limit(1)) is not None:
        return

    units = [
        Unit(
            unit_code="FIT",
            unit_name="Khoa Công nghệ Thông tin",
            unit_type="FACULTY",
            leader_email="leader.fit@ueh.edu.vn",
        ),
        Unit(
            unit_code="KHDT_KT",
            unit_name="Phòng Kế hoạch đào tạo – Khảo thí",
            unit_type="OFFICE",
            leader_email="kien.vm@ueh.edu.vn",
        ),
        Unit(
            unit_code="CSVC",
            unit_name="Phòng Cơ sở vật chất",
            unit_type="OFFICE",
            leader_email="vu.cn@ueh.edu.vn",
        ),
        Unit(
            unit_code="YOUTH",
            unit_name="Đoàn Thanh niên – Hội Sinh viên",
            unit_type="YOUTH_UNION",
            leader_email="youth.hsv@ueh.edu.vn",
        ),
    ]
    db.add_all(units)
    db.flush()
    unit_map = {u.unit_code: u.unit_id for u in units}

    pw_hash = hash_password(DEMO_PASSWORD)
    users = [
        User(
            username="lecturer1",
            full_name="Nguyen Duc Tam (Lecturer)",
            ueh_email="tam.nd@ueh.edu.vn",
            phone="0901-000-001",
            password_hash=pw_hash,
            role=UserRole.LECTURER_STAFF.value,
            unit_id=unit_map["FIT"],
        ),
        User(
            username="student1",
            full_name="Nguyen Truong An (Club Rep.)",
            ueh_email="an.nt@ueh.edu.vn",
            phone="0901-000-002",
            password_hash=pw_hash,
            role=UserRole.STUDENT_CLUB.value,
            unit_id=unit_map["YOUTH"],
        ),
        User(
            username="leader1",
            full_name="Dr. Tran Minh Khoa (FIT Unit Leader)",
            ueh_email="leader.fit@ueh.edu.vn",
            phone="0901-000-003",
            password_hash=pw_hash,
            role=UserRole.UNIT_LEADER.value,
            unit_id=unit_map["FIT"],
        ),
        User(
            username="youth1",
            full_name="Le Thao Vy (Youth Union Rep.)",
            ueh_email="youth.hsv@ueh.edu.vn",
            phone="0901-000-004",
            password_hash=pw_hash,
            role=UserRole.YOUTH_UNION.value,
            unit_id=unit_map["YOUTH"],
        ),
        User(
            username="officer1",
            full_name="Vu Minh Kien (P. KHĐT-KT Officer)",
            ueh_email="kien.vm@ueh.edu.vn",
            phone="(028) 3829-5299 ext. 105",
            password_hash=pw_hash,
            role=UserRole.KHDT_KT_OFFICER.value,
            unit_id=unit_map["KHDT_KT"],
        ),
        User(
            username="csvc1",
            full_name="Cu Nguyen Vu (P. CSVC Staff)",
            ueh_email="vu.cn@ueh.edu.vn",
            phone="0901-000-006",
            password_hash=pw_hash,
            role=UserRole.CSVC_STAFF.value,
            unit_id=unit_map["CSVC"],
        ),
        User(
            username="admin1",
            full_name="System Administrator",
            ueh_email="admin@ueh.edu.vn",
            phone="0901-000-099",
            password_hash=pw_hash,
            role=UserRole.SYSTEM_ADMIN.value,
            unit_id=unit_map["KHDT_KT"],
        ),
    ]
    db.add_all(users)
    db.flush()

    rooms = [
        Room(
            campus="CS-A",
            room_name="P.201",
            room_type=RoomType.LECTURE_HALL.value,
            capacity=50,
            equipment_json=json.dumps(["Projector", "Wireless Mic", "Whiteboard"]),
            room_status=RoomStatus.ACTIVE.value,
        ),
        Room(
            campus="CS-B",
            room_name="P.302",
            room_type=RoomType.LECTURE_HALL.value,
            capacity=80,
            equipment_json=json.dumps(["Projector", "Smartboard", "AC"]),
            room_status=RoomStatus.ACTIVE.value,
        ),
        Room(
            campus="CS-B",
            room_name="H.101",
            room_type=RoomType.LECTURE_HALL.value,
            capacity=150,
            equipment_json=json.dumps(["Audio System", "Dual Projector", "Stage"]),
            room_status=RoomStatus.ACTIVE.value,
        ),
        Room(
            campus="CS-B",
            room_name="PM.301",
            room_type=RoomType.COMPUTER_LAB.value,
            capacity=45,
            equipment_json=json.dumps(["45 PCs", "LAN", "Python/VSCode", "Projector"]),
            room_status=RoomStatus.ACTIVE.value,
        ),
        Room(
            campus="CS-N",
            room_name="PM.302",
            room_type=RoomType.COMPUTER_LAB.value,
            capacity=50,
            equipment_json=json.dumps(["50 PCs", "LAN", "Projector", "AC"]),
            room_status=RoomStatus.ACTIVE.value,
        ),
        Room(
            campus="CS-A",
            room_name="P.404",
            room_type=RoomType.SEMINAR_ROOM.value,
            capacity=35,
            equipment_json=json.dumps(["TV Display", "Whiteboard"]),
            room_status=RoomStatus.UNDER_MAINTENANCE.value,
        ),
    ]
    db.add_all(rooms)
    db.flush()
    room_map = {r.room_name: r for r in rooms}

    configs = [
        SystemConfig(
            config_key="lead_time_working_days",
            config_value="3",
            description="Minimum working days lead time before Urgent flag (BR-01)",
        ),
        SystemConfig(
            config_key="annual_plan_cutoff_month",
            config_value="12",
            description="Month cutoff for Form KHĐTKT.QT.13.01 prior to target year (BR-02)",
        ),
        SystemConfig(
            config_key="checkin_window_before_min",
            config_value="15",
            description="Minutes before shift start when Check-in opens (BR-07)",
        ),
        SystemConfig(
            config_key="checkin_window_after_min",
            config_value="20",
            description="Minutes after shift start before No-Show auto-release (BR-07)",
        ),
        SystemConfig(
            config_key="archive_retention_days",
            config_value="365",
            description="Minimum days sealed dossiers are protected from deletion (BR-08)",
        ),
        SystemConfig(
            config_key="urgent_officer_email",
            config_value="khdtkt.hotline@ueh.edu.vn",
            description="Direct email surfaced on Urgent < 3 working day submissions (UC-06)",
        ),
        SystemConfig(
            config_key="urgent_officer_phone",
            config_value="(028) 3829-5299 ext. 105",
            description="Direct phone surfaced on Urgent < 3 working day submissions (UC-06)",
        ),
        SystemConfig(
            config_key="public_holidays_json",
            config_value=json.dumps(
                ["2026-01-01", "2026-04-30", "2026-05-01", "2026-09-02", "2027-01-01"]
            ),
            description="ISO list of public holidays excluded from working-day counts (BR-01)",
        ),
    ]
    db.add_all(configs)

    base_day = date.today() + timedelta(days=5)
    now = utc_now()
    uis_rows = [
        UisSchedule(
            campus="CS-B",
            room_id=room_map["P.302"].room_id,
            schedule_date=base_day,
            usage_shift=UsageShift.SHIFT_1.value,
            course_code="Software Systems",
            schedule_type="LECTURE",
            synced_at=now,
        ),
        UisSchedule(
            campus="CS-B",
            room_id=room_map["PM.301"].room_id,
            schedule_date=base_day,
            usage_shift=UsageShift.SHIFT_2.value,
            course_code="Database Lab",
            schedule_type="EXAM",
            synced_at=now,
        ),
        UisSchedule(
            campus="CS-A",
            room_id=room_map["P.201"].room_id,
            schedule_date=base_day + timedelta(days=1),
            usage_shift=UsageShift.SHIFT_3.value,
            course_code="Microeconomics",
            schedule_type="LECTURE",
            synced_at=now,
        ),
    ]
    db.add_all(uis_rows)

    user_map = {u.username: u for u in users}
    demo_date_1 = date.today() + timedelta(days=12)
    demo_date_2 = date.today() + timedelta(days=13)
    demo_date_3 = date.today() + timedelta(days=14)

    # 1. Confirmed booking so Public Schedule, Allocations & Handover show live data on open
    demo_req_1 = RoomRequest(
        request_code="BK-2026-001",
        channel=RequestChannel.ONLINE_EVENT.value,
        requester_id=user_map["lecturer1"].user_id,
        unit_id=unit_map["FIT"],
        course_section_id="Capstone Design Review Workshop",
        num_days=1,
        usage_date=demo_date_1,
        shift=UsageShift.SHIFT_2.value,
        room_type=RoomType.LECTURE_HALL.value,
        min_capacity=40,
        campus="CS-A",
        preferred_room_id=room_map["P.201"].room_id,
        reason="Department capstone design review workshop",
        is_urgent=False,
        status=RoomRequestStatus.ROOM_ALLOCATED.value,
        decision_note="Assigned Room P.201 (Campus A) and published to schedule.",
    )
    # 2. Pending P. KHĐT-KT scheduling request
    demo_req_2 = RoomRequest(
        request_code="BK-2026-002",
        channel=RequestChannel.ONLINE_MAKEUP.value,
        requester_id=user_map["lecturer1"].user_id,
        unit_id=unit_map["FIT"],
        course_section_id="Python Lab — Make-up Session",
        num_days=1,
        usage_date=demo_date_2,
        shift=UsageShift.SHIFT_3.value,
        room_type=RoomType.COMPUTER_LAB.value,
        min_capacity=40,
        campus="CS-B",
        preferred_room_id=room_map["PM.301"].room_id,
        reason="Make-up computer lab session for students",
        missed_date=date.today() - timedelta(days=2),
        missed_shift=UsageShift.SHIFT_1.value,
        missed_reason="Campus electrical maintenance",
        is_urgent=False,
        status=RoomRequestStatus.PENDING_KHDT_INTAKE.value,
    )
    # 3. Pending Youth Union approval request
    demo_req_3 = RoomRequest(
        request_code="BK-2026-003",
        channel=RequestChannel.CLUB_YOUTH_UNION.value,
        requester_id=user_map["student1"].user_id,
        unit_id=unit_map["YOUTH"],
        course_section_id="Student IT Club Kickoff",
        num_days=1,
        usage_date=demo_date_3,
        shift=UsageShift.SHIFT_4.value,
        room_type=RoomType.LECTURE_HALL.value,
        min_capacity=60,
        campus="CS-B",
        preferred_room_id=room_map["H.101"].room_id,
        reason="Student IT Club kickoff & team formation",
        is_urgent=False,
        status=RoomRequestStatus.PENDING_UNIT_APPROVAL.value,
    )
    db.add_all([demo_req_1, demo_req_2, demo_req_3])
    db.flush()

    db.add(
        RoomAllocation(
            request_id=demo_req_1.request_id,
            room_id=room_map["P.201"].room_id,
            alloc_date=demo_date_1,
            usage_shift=UsageShift.SHIFT_2.value,
            alloc_status=AllocationStatus.CONFIRMED.value,
            active_slot_key=make_active_slot_key(
                room_map["P.201"].room_id, demo_date_1, UsageShift.SHIFT_2.value
            ),
            version=1,
            published_to_web=True,
        )
    )
    db.add(
        AuditLog(
            request_id=demo_req_1.request_id,
            actor_id=user_map["officer1"].user_id,
            action="ROOM_ALLOCATED",
            old_status=RoomRequestStatus.PENDING_KHDT_INTAKE.value,
            new_status=RoomRequestStatus.ROOM_ALLOCATED.value,
            details="Confirmed room allocation: P.201 (Campus A).",
            timestamp=now,
        )
    )
    db.commit()
