"""Acceptance test suite covering TC-01 .. TC-12 from Midterm Report Table 6.2."""

from datetime import date, datetime, timedelta

from fastapi.testclient import TestClient

from tests.conftest import login_as


def _next_workday_offset(min_workdays: int) -> date:
    cursor = date.today()
    found = 0
    while found < min_workdays:
        cursor += timedelta(days=1)
        if cursor.weekday() < 5:
            found += 1
    return cursor


def test_tc01_sso_login_and_rbac(client: TestClient):
    for username, expected_role in [
        ("lecturer1", "LECTURER_STAFF"),
        ("student1", "STUDENT_CLUB"),
        ("leader1", "UNIT_LEADER"),
        ("youth1", "YOUTH_UNION"),
        ("officer1", "KHDT_KT_OFFICER"),
        ("csvc1", "CSVC_STAFF"),
        ("admin1", "SYSTEM_ADMIN"),
    ]:
        headers = login_as(client, username)
        me = client.get("/api/auth/me", headers=headers)
        assert me.status_code == 200
        assert me.json()["role"] == expected_role

    # Student cannot read P. KHĐT-KT scheduling queue
    student_headers = login_as(client, "student1")
    assert client.get("/api/scheduling/queue", headers=student_headers).status_code == 403


def test_tc02_standard_request_ge_3_working_days(client: TestClient):
    lec = login_as(client, "lecturer1")
    target = _next_workday_offset(5)
    res = client.post(
        "/api/requests",
        headers=lec,
        json={
            "channel": "ONLINE_MAKEUP",
            "course_section_id": "IT2010-MK-01",
            "num_days": 1,
            "usage_date": target.isoformat(),
            "shift": "SHIFT_3",
            "room_type": "COMPUTER_LAB",
            "min_capacity": 40,
            "campus": "CS-B",
            "reason": "Make-up lab session",
            "missed_date": (date.today() - timedelta(days=2)).isoformat(),
            "missed_shift": "SHIFT_1",
            "missed_reason": "Power outage",
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()
    assert data["status"] == "PENDING_KHDT_INTAKE"
    assert data["is_urgent"] is False
    # Notifications queued via Observer (UEH_EMAIL + PORTAL)
    notifs = client.get("/api/notifications", headers=lec).json()
    assert {n["channel"] for n in notifs} == {"UEH_EMAIL", "PORTAL"}
    read_res = client.post("/api/notifications/read-all", headers=lec)
    assert read_res.status_code == 200
    assert read_res.json()["updated"] >= 2


def test_tc03_urgent_boundary_lt_3_working_days(client: TestClient):
    lec = login_as(client, "lecturer1")
    urgent_date = _next_workday_offset(2)
    res = client.post(
        "/api/requests",
        headers=lec,
        json={
            "channel": "ONLINE_EVENT",
            "course_section_id": "URGENT-SEM-01",
            "num_days": 1,
            "usage_date": urgent_date.isoformat(),
            "shift": "SHIFT_2",
            "room_type": "LECTURE_HALL",
            "min_capacity": 30,
            "campus": "CS-A",
            "reason": "Urgent defense review",
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()
    assert data["is_urgent"] is True
    assert "khdtkt.hotline@ueh.edu.vn" in data["urgent_officer_contact"]
    assert "(028) 3829-5299" in data["urgent_officer_contact"]


def test_tc04_annual_plan_qt1301_and_unit_approval(client: TestClient):
    lec = login_as(client, "lecturer1")
    leader = login_as(client, "leader1")

    plan_res = client.post(
        "/api/annual-plans",
        headers=lec,
        json={
            "academic_year": 2027,
            "title": "FIT Annual Computer Lab Plan 2027",
            "submitted_at": "2026-11-15T10:00:00",
            "items": [
                {
                    "course_section_id": "FIT-EXAM-2027",
                    "usage_date": "2027-02-20",
                    "shift": "SHIFT_1",
                    "num_days": 1,
                    "room_type": "COMPUTER_LAB",
                    "min_capacity": 45,
                    "campus": "CS-B",
                }
            ],
        },
    )
    assert plan_res.status_code == 201, plan_res.text
    plan_id = plan_res.json()["plan_id"]
    assert plan_res.json()["is_overdue_dec"] is False

    # Blank-reason reject must be blocked (HTTP 422)
    bad_rej = client.post(
        f"/api/approvals/annual-plans/{plan_id}/decision",
        headers=leader,
        json={"decision": "REJECT", "reason": "   "},
    )
    assert bad_rej.status_code == 422

    # Valid approval routes spawned request to P. KHĐT-KT queue
    ok_app = client.post(
        f"/api/approvals/annual-plans/{plan_id}/decision",
        headers=leader,
        json={"decision": "APPROVE"},
    )
    assert ok_app.status_code == 200, ok_app.text
    assert ok_app.json()["plan"]["approval_status"] == "UNIT_APPROVED"
    assert len(ok_app.json()["spawned_requests"]) == 1
    assert ok_app.json()["spawned_requests"][0]["status"] == "PENDING_KHDT_INTAKE"


def test_tc05_online_appendix_field_validation_br09(client: TestClient):
    lec = login_as(client, "lecturer1")
    target = _next_workday_offset(5)
    res = client.post(
        "/api/requests",
        headers=lec,
        json={
            "channel": "ONLINE_MAKEUP",
            "course_section_id": "LHP-BAD-01",
            "num_days": 4,  # Exceeds BR-09 max 3 days
            "usage_date": target.isoformat(),
            "shift": "SHIFT_1",
            "room_type": "LECTURE_HALL",
            "min_capacity": 30,
            "campus": "CS-B",
            "reason": "Missing missed fields",
        },
    )
    assert res.status_code == 422
    details = res.json()["details"]
    assert "num_days" in details
    assert "missed_reason" in details


def test_tc06_conflict_detection_and_alternative_suggestion(client: TestClient):
    lec = login_as(client, "lecturer1")
    off = login_as(client, "officer1")
    # Seeded UIS clash: P.302 on today+5 SHIFT_1
    clash_date = date.today() + timedelta(days=5)
    rooms = client.get("/api/admin/rooms", headers=lec).json()
    p302 = next(r for r in rooms if r["room_name"] == "P.302")

    req = client.post(
        "/api/requests",
        headers=lec,
        json={
            "channel": "ONLINE_EVENT",
            "course_section_id": "CLASH-01",
            "num_days": 1,
            "usage_date": clash_date.isoformat(),
            "shift": "SHIFT_1",
            "room_type": "LECTURE_HALL",
            "min_capacity": 40,
            "campus": "CS-B",
            "preferred_room_id": p302["room_id"],
            "reason": "Should clash with seeded UIS",
        },
    ).json()

    chk = client.post(
        f"/api/scheduling/requests/{req['request_id']}/conflict-check",
        headers=off,
        json={"room_id": p302["room_id"]},
    )
    assert chk.status_code == 200
    assert chk.json()["has_conflict"] is True
    assert len(chk.json()["suggested_alternatives"]) >= 1

    alloc_attempt = client.post(
        f"/api/scheduling/requests/{req['request_id']}/allocate",
        headers=off,
        json={"room_id": p302["room_id"]},
    )
    assert alloc_attempt.status_code == 409


def test_tc07_concurrent_double_approval_lock(client: TestClient):
    lec = login_as(client, "lecturer1")
    off = login_as(client, "officer1")
    target = _next_workday_offset(6)
    rooms = client.get("/api/admin/rooms", headers=lec).json()
    p302 = next(r for r in rooms if r["room_name"] == "P.302")

    r1 = client.post(
        "/api/requests",
        headers=lec,
        json={
            "channel": "ONLINE_EVENT",
            "course_section_id": "RACE-1",
            "num_days": 1,
            "usage_date": target.isoformat(),
            "shift": "SHIFT_4",
            "room_type": "LECTURE_HALL",
            "min_capacity": 40,
            "campus": "CS-B",
            "reason": "Race A",
        },
    ).json()
    r2 = client.post(
        "/api/requests",
        headers=lec,
        json={
            "channel": "ONLINE_EVENT",
            "course_section_id": "RACE-2",
            "num_days": 1,
            "usage_date": target.isoformat(),
            "shift": "SHIFT_4",
            "room_type": "LECTURE_HALL",
            "min_capacity": 40,
            "campus": "CS-B",
            "reason": "Race B",
        },
    ).json()

    a1 = client.post(
        f"/api/scheduling/requests/{r1['request_id']}/allocate",
        headers=off,
        json={"room_id": p302["room_id"]},
    )
    a2 = client.post(
        f"/api/scheduling/requests/{r2['request_id']}/allocate",
        headers=off,
        json={"room_id": p302["room_id"]},
    )
    assert a1.status_code == 200
    assert a2.status_code == 409


def test_tc08_maintenance_lock_and_room_swap(client: TestClient):
    lec = login_as(client, "lecturer1")
    off = login_as(client, "officer1")
    csvc = login_as(client, "csvc1")
    target = _next_workday_offset(6)
    rooms = client.get("/api/admin/rooms", headers=lec).json()
    pm301 = next(r for r in rooms if r["room_name"] == "PM.301")
    pm302 = next(r for r in rooms if r["room_name"] == "PM.302")

    req = client.post(
        "/api/requests",
        headers=lec,
        json={
            "channel": "ONLINE_EVENT",
            "course_section_id": "SWAP-LAB-01",
            "num_days": 1,
            "usage_date": target.isoformat(),
            "shift": "SHIFT_3",
            "room_type": "COMPUTER_LAB",
            "min_capacity": 40,
            "campus": "CS-B",
            "reason": "Lab workshop",
        },
    ).json()
    alloc = client.post(
        f"/api/scheduling/requests/{req['request_id']}/allocate",
        headers=off,
        json={"room_id": pm301["room_id"]},
    ).json()["allocations"][0]

    # P. CSVC locks PM.301 for maintenance
    lock = client.post(
        f"/api/handover/rooms/{pm301['room_id']}/maintenance",
        headers=csvc,
        json={"room_status": "UNDER_MAINTENANCE", "reason": "AC failure"},
    )
    assert lock.status_code == 200
    assert alloc["allocation_id"] in lock.json()["impacted_allocation_ids"]

    # Excluded from availability matrix
    avail = client.get(f"/api/availability?usage_date={target.isoformat()}").json()
    locked_row = next(r for r in avail if r["room_id"] == pm301["room_id"])
    assert locked_row["slots"][0]["status"] == "UNDER_MAINTENANCE"

    # Officer swaps allocation to PM.302
    swapped = client.post(
        f"/api/scheduling/allocations/{alloc['allocation_id']}/swap",
        headers=off,
        json={"new_room_id": pm302["room_id"], "reason": "Swapped due to AC failure"},
    )
    assert swapped.status_code == 200
    assert swapped.json()["room_id"] == pm302["room_id"]


def test_tc09_checkin_handover_vs_noshow_autorelease(client: TestClient):
    lec = login_as(client, "lecturer1")
    off = login_as(client, "officer1")
    csvc = login_as(client, "csvc1")
    target = _next_workday_offset(7)
    rooms = client.get("/api/admin/rooms", headers=lec).json()
    room_a = next(r for r in rooms if r["room_name"] == "P.201")
    room_b = next(r for r in rooms if r["room_name"] == "P.302")

    req_a = client.post(
        "/api/requests",
        headers=lec,
        json={
            "channel": "ONLINE_EVENT",
            "course_section_id": "SHIFT-A",
            "num_days": 1,
            "usage_date": target.isoformat(),
            "shift": "SHIFT_1",
            "room_type": "LECTURE_HALL",
            "min_capacity": 40,
            "campus": "CS-A",
            "reason": "On-time shift",
        },
    ).json()
    alloc_a = client.post(
        f"/api/scheduling/requests/{req_a['request_id']}/allocate",
        headers=off,
        json={"room_id": room_a["room_id"]},
    ).json()["allocations"][0]

    req_b = client.post(
        "/api/requests",
        headers=lec,
        json={
            "channel": "ONLINE_EVENT",
            "course_section_id": "SHIFT-B",
            "num_days": 1,
            "usage_date": target.isoformat(),
            "shift": "SHIFT_1",
            "room_type": "LECTURE_HALL",
            "min_capacity": 40,
            "campus": "CS-B",
            "reason": "Absent shift",
        },
    ).json()
    alloc_b = client.post(
        f"/api/scheduling/requests/{req_b['request_id']}/allocate",
        headers=off,
        json={"room_id": room_b["room_id"]},
    ).json()["allocations"][0]

    # Shift A checks in within window (-15 to +20) and completes handover
    ontime = datetime.combine(target, datetime.strptime("07:05", "%H:%M").time()).isoformat()
    assert (
        client.post(
            f"/api/handover/allocations/{alloc_a['allocation_id']}/checkin",
            headers=csvc,
            json={"check_in_at": ontime, "enforce_window": True},
        ).status_code
        == 200
    )
    done_a = client.post(
        f"/api/handover/allocations/{alloc_a['allocation_id']}/complete",
        headers=csvc,
        json={"notes": "All equipment OK"},
    )
    assert done_a.status_code == 200
    assert done_a.json()["alloc_status"] == "COMPLETED"

    # Shift B exceeds +20 min grace window -> No-Show auto-releases Room B immediately
    late = datetime.combine(target, datetime.strptime("07:25", "%H:%M").time()).isoformat()
    ns = client.post(
        f"/api/handover/allocations/{alloc_b['allocation_id']}/noshow",
        headers=csvc,
        json={"evaluated_at": late, "enforce_grace": True},
    )
    assert ns.status_code == 200
    assert ns.json()["alloc_status"] == "NO_SHOW_RELEASED"

    avail = client.get(f"/api/availability?usage_date={target.isoformat()}").json()
    b_row = next(r for r in avail if r["room_id"] == room_b["room_id"])
    assert b_row["slots"][0]["status"] == "FREE"


def test_tc10_uis_timetable_sync_and_website_publish(client: TestClient):
    lec = login_as(client, "lecturer1")
    off = login_as(client, "officer1")
    target = _next_workday_offset(8)
    rooms = client.get("/api/admin/rooms", headers=lec).json()
    h101 = next(r for r in rooms if r["room_name"] == "H.101")
    p201 = next(r for r in rooms if r["room_name"] == "P.201")

    sync = client.post(
        "/api/uis/sync",
        headers=off,
        json={
            "items": [
                {
                    "room_id": h101["room_id"],
                    "schedule_date": target.isoformat(),
                    "usage_shift": "SHIFT_2",
                    "course_code": "UIS-SYNC-999",
                    "schedule_type": "EXAM",
                }
            ]
        },
    )
    assert sync.status_code == 200
    assert sync.json()["inserted"] == 1

    avail = client.get(f"/api/availability?usage_date={target.isoformat()}").json()
    h_row = next(r for r in avail if r["room_id"] == h101["room_id"])
    shift2 = next(s for s in h_row["slots"] if s["shift"] == "SHIFT_2")
    assert shift2["status"] == "BOOKED_UIS"

    # Approve a request -> visible immediately on unauthenticated public Website
    req = client.post(
        "/api/requests",
        headers=lec,
        json={
            "channel": "ONLINE_EVENT",
            "course_section_id": "PUB-WEB-01",
            "num_days": 1,
            "usage_date": target.isoformat(),
            "shift": "SHIFT_3",
            "room_type": "LECTURE_HALL",
            "min_capacity": 40,
            "campus": "CS-A",
            "reason": "Public publish test",
        },
    ).json()
    assert (
        client.post(
            f"/api/scheduling/requests/{req['request_id']}/allocate",
            headers=off,
            json={"room_id": p201["room_id"]},
        ).status_code
        == 200
    )
    pub = client.get("/api/public/schedule").json()
    assert any(row["course_section_id"] == "PUB-WEB-01" for row in pub)
    allocs = client.get("/api/scheduling/allocations", headers=off)
    assert allocs.status_code == 200
    matched = next(a for a in allocs.json() if a["course_section_id"] == "PUB-WEB-01")
    assert matched["room_name"] == "P.201"
    assert matched["campus"] == "CS-A"
    assert matched["shift_label"] is not None


def test_tc11_one_year_archival_guard_and_retrieval(client: TestClient):
    lec = login_as(client, "lecturer1")
    off = login_as(client, "officer1")
    target = _next_workday_offset(5)

    req = client.post(
        "/api/requests",
        headers=lec,
        json={
            "channel": "ONLINE_EVENT",
            "course_section_id": "ARC-CASE-01",
            "num_days": 1,
            "usage_date": target.isoformat(),
            "shift": "SHIFT_5",
            "room_type": "LECTURE_HALL",
            "min_capacity": 30,
            "campus": "CS-B",
            "reason": "To be cancelled and archived",
        },
    ).json()
    client.post(
        f"/api/requests/{req['request_id']}/cancel",
        headers=lec,
        json={"reason": "Done"},
    )

    arc = client.post(
        "/api/archives/seal",
        headers=off,
        json={"request_ids": [req["request_id"]]},
    )
    assert arc.status_code == 201, arc.text
    arc_id = arc.json()["archive_id"]

    # Retrieve dossier quickly
    got = client.get(f"/api/archives/{arc_id}", headers=off)
    assert got.status_code == 200
    assert "ARC-CASE-01" in got.json()["dossier_snapshot_json"]

    # Attempt hard deletion before day 365 -> blocked with HTTP 409 (BR-08)
    blocked = client.delete(f"/api/archives/{arc_id}", headers=off)
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "RETENTION_LOCK_ACTIVE"


def test_tc12_unauthorized_direct_api_escalation_403_and_audit(client: TestClient):
    stu = login_as(client, "student1")
    off = login_as(client, "officer1")

    res1 = client.post(
        "/api/approvals/annual-plans/1/decision",
        headers=stu,
        json={"decision": "APPROVE"},
    )
    res2 = client.post(
        "/api/scheduling/requests/1/allocate",
        headers=stu,
        json={"room_id": 1},
    )
    assert res1.status_code == 403
    assert res2.status_code == 403

    logs = client.get("/api/audit-logs", headers=off).json()
    assert any(log["action"] == "UNAUTHORIZED_ACCESS_ATTEMPT" for log in logs)
