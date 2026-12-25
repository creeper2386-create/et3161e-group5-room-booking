"""Unit tests applying AAA, FIRST, EP/BVA & Test Doubles (Ch. 10)."""

from datetime import date, datetime, timedelta

import pytest

from app.domain.enums import RequestChannel, RoomRequestStatus, UsageShift
from app.domain.exceptions import RetentionViolationError, ValidationError
from app.domain.rules import (
    AnnualPlanDeadlineStrategy,
    ApprovalRoutingStrategy,
    CheckInWindowStrategy,
    LeadTimeRuleStrategy,
    OnlineFormRuleStrategy,
    RetentionPolicyStrategy,
    RuleConfig,
    count_working_days,
)
from app.integrations.notification_observer import (
    NotificationDispatcher,
    NotificationEvent,
)


class FakeNotificationSink:
    """In-memory Test Double (Spy/Fake) capturing emitted Observer events."""

    def __init__(self) -> None:
        self.saved: list[tuple[int, str, str, str, int | None]] = []

    def save_notification(
        self,
        user_id: int,
        channel: str,
        subject: str,
        body: str,
        request_id: int | None = None,
    ) -> None:
        self.saved.append((user_id, channel, subject, body, request_id))


def test_working_days_skips_weekend_and_holiday():
    # Arrange: Friday 2026-05-01 is a holiday; Sat/Sun follow
    holidays = frozenset({date(2026, 5, 1)})
    start = date(2026, 4, 29)  # Wednesday
    # Act: count up to Tuesday 2026-05-05 (Thu Apr 30, Mon May 4, Tue May 5)
    days = count_working_days(start, date(2026, 5, 5), holidays)
    # Assert
    assert days == 3


@pytest.mark.parametrize(
    ("target_date", "expected_urgent"),
    [
        (date(2026, 11, 10), True),   # 1 working day (BVA: < 3)
        (date(2026, 11, 11), True),   # 2 working days (BVA: boundary below)
        (date(2026, 11, 12), False),  # 3 working days (BVA: exact boundary)
        (date(2026, 11, 16), False),  # 5 working days (spanning weekend)
    ],
)
def test_lead_time_rule_bva(target_date: date, expected_urgent: bool):
    # Arrange: Monday 2026-11-09
    cfg = RuleConfig(lead_time_working_days=3)
    strategy = LeadTimeRuleStrategy()
    # Act
    ev = strategy.evaluate(date(2026, 11, 9), target_date, cfg)
    # Assert
    assert ev.is_urgent is expected_urgent
    assert (ev.officer_contact is not None) is expected_urgent


@pytest.mark.parametrize("num_days", [0, 4, -1])
def test_online_form_rule_rejects_invalid_days_bva(num_days: int):
    strategy = OnlineFormRuleStrategy()
    with pytest.raises(ValidationError) as exc_info:
        strategy.validate(
            channel=RequestChannel.ONLINE_EVENT,
            course_section_id="EVT-01",
            num_days=num_days,
            missed_date=None,
            missed_shift=None,
            missed_reason=None,
        )
    assert "num_days" in exc_info.value.details


def test_online_form_rule_accepts_1_to_3_days_and_requires_makeup_fields():
    strategy = OnlineFormRuleStrategy()
    # Valid boundaries: 1 and 3
    strategy.validate(RequestChannel.ONLINE_EVENT, "EVT-1", 1, None, None, None)
    strategy.validate(RequestChannel.ONLINE_EVENT, "EVT-3", 3, None, None, None)

    # Missing make-up fields rejected
    with pytest.raises(ValidationError) as exc_info:
        strategy.validate(
            channel=RequestChannel.ONLINE_MAKEUP,
            course_section_id="LHP-01",
            num_days=1,
            missed_date=None,
            missed_shift=None,
            missed_reason="",
        )
    assert "missed_date" in exc_info.value.details
    assert "missed_shift" in exc_info.value.details
    assert "missed_reason" in exc_info.value.details


def test_annual_plan_december_cutoff_bva():
    cfg = RuleConfig(annual_plan_cutoff_month=12)
    strategy = AnnualPlanDeadlineStrategy()
    assert strategy.is_overdue(datetime(2026, 11, 30, 23, 59), 2027, cfg) is False
    assert strategy.is_overdue(datetime(2026, 12, 1, 0, 0), 2027, cfg) is True


def test_approval_routing_strategy_ep():
    strategy = ApprovalRoutingStrategy()
    assert strategy.initial_status(RequestChannel.CLUB_YOUTH_UNION) == (
        RoomRequestStatus.PENDING_UNIT_APPROVAL
    )
    assert strategy.initial_status(RequestChannel.ANNUAL_PLAN_QT1301) == (
        RoomRequestStatus.PENDING_UNIT_APPROVAL
    )
    assert strategy.initial_status(RequestChannel.ONLINE_MAKEUP) == (
        RoomRequestStatus.PENDING_KHDT_INTAKE
    )
    assert strategy.initial_status(RequestChannel.ONLINE_EVENT) == (
        RoomRequestStatus.PENDING_KHDT_INTAKE
    )


@pytest.mark.parametrize(
    ("offset_min", "valid", "noshow"),
    [
        (-16, False, False),
        (-15, True, False),
        (0, True, False),
        (20, True, False),
        (21, False, True),
    ],
)
def test_checkin_window_bva(offset_min: int, valid: bool, noshow: bool):
    cfg = RuleConfig(checkin_window_before_min=15, checkin_window_after_min=20)
    strategy = CheckInWindowStrategy()
    target_date = date(2026, 12, 10)
    evaluated_at = datetime(2026, 12, 10, 7, 0) + timedelta(minutes=offset_min)
    ev = strategy.evaluate(target_date, UsageShift.SHIFT_1, evaluated_at, cfg)
    assert ev.is_valid_window is valid
    assert ev.is_noshow_eligible is noshow


def test_retention_policy_bva():
    strategy = RetentionPolicyStrategy()
    retain_until = datetime(2027, 12, 25, 0, 0)
    # Day 364 -> blocked
    with pytest.raises(RetentionViolationError):
        strategy.ensure_deletable(retain_until, retain_until - timedelta(days=1), "ARC-001")
    # Day 366 -> allowed
    strategy.ensure_deletable(retain_until, retain_until + timedelta(days=1), "ARC-001")


def test_notification_dispatcher_observer_double():
    fake_sink = FakeNotificationSink()
    dispatcher = NotificationDispatcher.with_sql_sink(fake_sink)
    dispatcher.notify(
        NotificationEvent(
            recipient_user_id=10,
            subject="Allocated",
            body="Room P.302 confirmed",
            request_id=42,
        )
    )
    assert len(fake_sink.saved) == 2
    channels = {row[1] for row in fake_sink.saved}
    assert channels == {"UEH_EMAIL", "PORTAL"}
