"""Integration tests: concurrent DB lock, UIS fallback & No-Show slot reuse."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

from sqlalchemy import select

from app.db.models import Room, User
from app.domain.enums import AllocationStatus, RequestChannel, UsageShift
from app.domain.exceptions import ConflictError
from app.services.handover_service import HandoverService
from app.services.request_service import RequestService
from app.services.scheduling_service import SchedulingService


def test_concurrent_allocation_atomic_unique_lock(db_engine):
    _eng, session_factory = db_engine
    usage_date = date.today() + timedelta(days=10)

    with session_factory() as db:
        lecturer = db.scalar(select(User).where(User.username == "lecturer1"))
        room = db.scalar(select(Room).where(Room.room_name == "H.101"))
        assert lecturer and room
        req_svc = RequestService(db)
        r1 = req_svc.create_request(
            lecturer,
            channel=RequestChannel.ONLINE_EVENT.value,
            course_section_id="CONC-A",
            num_days=1,
            usage_date=usage_date,
            shift=UsageShift.SHIFT_3.value,
            room_type="LECTURE_HALL",
            min_capacity=50,
            campus="CS-B",
            reason="Concurrent approval test A",
        )
        r2 = req_svc.create_request(
            lecturer,
            channel=RequestChannel.ONLINE_EVENT.value,
            course_section_id="CONC-B",
            num_days=1,
            usage_date=usage_date,
            shift=UsageShift.SHIFT_3.value,
            room_type="LECTURE_HALL",
            min_capacity=50,
            campus="CS-B",
            reason="Concurrent approval test B",
        )
        req1_id, req2_id, room_id = r1.request_id, r2.request_id, room.room_id

    def attempt_allocate(req_id: int) -> str:
        with session_factory() as thread_db:
            officer = thread_db.scalar(select(User).where(User.username == "officer1"))
            assert officer is not None
            try:
                SchedulingService(thread_db).allocate_room(req_id, officer, room_id=room_id)
                return "OK"
            except ConflictError:
                return "CONFLICT"

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(attempt_allocate, [req1_id, req2_id]))

    assert outcomes.count("OK") == 1
    assert outcomes.count("CONFLICT") == 1


def test_uis_timeout_fallback_and_slot_reuse_after_noshow(db_session):
    usage_date = date.today() + timedelta(days=9)
    lecturer = db_session.scalar(select(User).where(User.username == "lecturer1"))
    officer = db_session.scalar(select(User).where(User.username == "officer1"))
    csvc = db_session.scalar(select(User).where(User.username == "csvc1"))
    room = db_session.scalar(select(Room).where(Room.room_name == "PM.302"))
    assert lecturer and officer and csvc and room

    req_svc = RequestService(db_session)
    sched_svc = SchedulingService(db_session)
    ho_svc = HandoverService(db_session)

    req1 = req_svc.create_request(
        lecturer,
        channel=RequestChannel.ONLINE_EVENT.value,
        course_section_id="REUSE-1",
        num_days=1,
        usage_date=usage_date,
        shift=UsageShift.SHIFT_1.value,
        room_type="COMPUTER_LAB",
        min_capacity=30,
        campus="CS-N",
        reason="First booking",
    )
    # Check UIS timeout fallback flag (Table 4.6 E2)
    check = sched_svc.check_slot_conflicts(req1, room_id=room.room_id, simulate_uis_timeout=True)
    assert check["uis_fallback_used"] is True
    assert check["has_conflict"] is False

    _, allocs1 = sched_svc.allocate_room(req1.request_id, officer, room_id=room.room_id)
    alloc1 = allocs1[0]
    ho_svc.mark_ready(alloc1.allocation_id, csvc)
    late_ts = datetime.combine(usage_date, datetime.strptime("07:25", "%H:%M").time())
    noshow_alloc = ho_svc.mark_noshow(
        alloc1.allocation_id, csvc, evaluated_at=late_ts, enforce_grace=True
    )
    assert noshow_alloc.alloc_status == AllocationStatus.NO_SHOW_RELEASED.value
    assert noshow_alloc.active_slot_key is None

    # Now a second request can immediately reuse the exact freed slot!
    req2 = req_svc.create_request(
        lecturer,
        channel=RequestChannel.ONLINE_EVENT.value,
        course_section_id="REUSE-2",
        num_days=1,
        usage_date=usage_date,
        shift=UsageShift.SHIFT_1.value,
        room_type="COMPUTER_LAB",
        min_capacity=30,
        campus="CS-N",
        reason="Rebooking freed slot",
    )
    _, allocs2 = sched_svc.allocate_room(req2.request_id, officer, room_id=room.room_id)
    assert allocs2[0].alloc_status == AllocationStatus.CONFIRMED.value
