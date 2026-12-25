"""Business rule strategies (Strategy Pattern) for KHĐTKT.QT.13 (BR-01..BR-10).

All statutory thresholds are injected via RuleConfig so administrators can
adjust policies via UC-03 without code changes or redeployment.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from app.domain.enums import (
    RequestChannel,
    RoomRequestStatus,
    UsageShift,
    shift_start_time,
)
from app.domain.exceptions import RetentionViolationError, ValidationError


@dataclass(frozen=True)
class RuleConfig:
    lead_time_working_days: int = 3
    annual_plan_cutoff_month: int = 12
    checkin_window_before_min: int = 15
    checkin_window_after_min: int = 20
    archive_retention_days: int = 365
    urgent_officer_email: str = "khdtkt.hotline@ueh.edu.vn"
    urgent_officer_phone: str = "(028) 3829-5299 ext. 105"
    public_holidays: frozenset[date] = field(default_factory=frozenset)

    @classmethod
    def from_kv(cls, kv: dict[str, str]) -> RuleConfig:
        holidays_raw = kv.get("public_holidays_json", "[]")
        try:
            holiday_list = json.loads(holidays_raw)
            holidays = frozenset(date.fromisoformat(d) for d in holiday_list)
        except (ValueError, TypeError):
            holidays = frozenset()
        return cls(
            lead_time_working_days=int(kv.get("lead_time_working_days", "3")),
            annual_plan_cutoff_month=int(kv.get("annual_plan_cutoff_month", "12")),
            checkin_window_before_min=int(kv.get("checkin_window_before_min", "15")),
            checkin_window_after_min=int(kv.get("checkin_window_after_min", "20")),
            archive_retention_days=int(kv.get("archive_retention_days", "365")),
            urgent_officer_email=kv.get("urgent_officer_email", "khdtkt.hotline@ueh.edu.vn"),
            urgent_officer_phone=kv.get("urgent_officer_phone", "(028) 3829-5299 ext. 105"),
            public_holidays=holidays,
        )


def count_working_days(
    start_date: date,
    target_date: date,
    holidays: frozenset[date] = frozenset(),
) -> int:
    """Count Mon-Fri working days strictly after start_date up to target_date inclusive."""
    if target_date <= start_date:
        return 0
    count = 0
    cursor = start_date + timedelta(days=1)
    while cursor <= target_date:
        if cursor.weekday() < 5 and cursor not in holidays:
            count += 1
        cursor += timedelta(days=1)
    return count


@dataclass(frozen=True)
class LeadTimeEvaluation:
    working_days: int
    is_urgent: bool
    officer_contact: str | None


class LeadTimeRuleStrategy:
    """BR-01: Standard requests require >= 3 working days; otherwise Urgent (UC-06)."""

    def evaluate(
        self,
        submitted_date: date,
        usage_date: date,
        config: RuleConfig,
    ) -> LeadTimeEvaluation:
        days = count_working_days(submitted_date, usage_date, config.public_holidays)
        if days < config.lead_time_working_days:
            contact = (
                f"Urgent (< {config.lead_time_working_days} working days): "
                f"contact P. KHĐT-KT directly at {config.urgent_officer_email} "
                f"or {config.urgent_officer_phone}."
            )
            return LeadTimeEvaluation(working_days=days, is_urgent=True, officer_contact=contact)
        return LeadTimeEvaluation(working_days=days, is_urgent=False, officer_contact=None)


class OnlineFormRuleStrategy:
    """BR-09: Online Appendix limits (1-3 days; make-up requires missed date/shift/reason)."""

    def validate(
        self,
        channel: RequestChannel,
        course_section_id: str,
        num_days: int,
        missed_date: date | None,
        missed_shift: UsageShift | str | None,
        missed_reason: str | None,
    ) -> None:
        errors: dict[str, str] = {}
        if not course_section_id or not course_section_id.strip():
            errors["course_section_id"] = "Course section / task ID is required (BR-09)."
        if num_days < 1 or num_days > 3:
            errors["num_days"] = (
                "Each online request must span between 1 and 3 days (BR-09)."
            )
        if channel == RequestChannel.ONLINE_MAKEUP:
            if missed_date is None:
                errors["missed_date"] = "Make-up request requires missed lecture date (BR-09)."
            if not missed_shift:
                errors["missed_shift"] = "Make-up request requires missed shift (BR-09)."
            if not missed_reason or not missed_reason.strip():
                errors["missed_reason"] = "Make-up request requires missed lecture reason (BR-09)."
        if errors:
            raise ValidationError(
                "Online registration form violates KHĐTKT.QT.13 Appendix constraints (BR-09).",
                details=errors,
            )


class AnnualPlanDeadlineStrategy:
    """BR-02: Form KHĐTKT.QT.13.01 must be submitted before December of the preceding year."""

    def is_overdue(self, submitted_at: datetime, academic_year: int, config: RuleConfig) -> bool:
        if submitted_at.year >= academic_year:
            return True
        if (
            submitted_at.year == academic_year - 1
            and submitted_at.month >= config.annual_plan_cutoff_month
        ):
            return True
        return False


class ApprovalRoutingStrategy:
    """BR-03: Route QT.13.01 & Club requests through Unit Leader / Youth Union first."""

    def initial_status(self, channel: RequestChannel) -> RoomRequestStatus:
        if channel in (RequestChannel.ANNUAL_PLAN_QT1301, RequestChannel.CLUB_YOUTH_UNION):
            return RoomRequestStatus.PENDING_UNIT_APPROVAL
        return RoomRequestStatus.PENDING_KHDT_INTAKE


@dataclass(frozen=True)
class CheckInEvaluation:
    diff_minutes: float
    is_valid_window: bool
    is_noshow_eligible: bool
    reason: str


class CheckInWindowStrategy:
    """BR-07: Check-in window defaults to -15 to +20 minutes around shift start."""

    def evaluate(
        self,
        alloc_date: date,
        usage_shift: UsageShift | str,
        evaluated_at: datetime,
        config: RuleConfig,
    ) -> CheckInEvaluation:
        scheduled_start = datetime.combine(alloc_date, shift_start_time(usage_shift))
        diff_minutes = (evaluated_at - scheduled_start).total_seconds() / 60.0
        if diff_minutes < -config.checkin_window_before_min:
            return CheckInEvaluation(
                diff_minutes=diff_minutes,
                is_valid_window=False,
                is_noshow_eligible=False,
                reason=(
                    f"Too early for Check-in ({diff_minutes:.0f} min). "
                    f"Window opens -{config.checkin_window_before_min} min before shift start."
                ),
            )
        if diff_minutes <= config.checkin_window_after_min:
            return CheckInEvaluation(
                diff_minutes=diff_minutes,
                is_valid_window=True,
                is_noshow_eligible=False,
                reason="Within valid Check-in window (BR-07).",
            )
        return CheckInEvaluation(
            diff_minutes=diff_minutes,
            is_valid_window=False,
            is_noshow_eligible=True,
            reason=(
                f"Check-in grace window expired (+{diff_minutes:.0f} min > "
                f"+{config.checkin_window_after_min} min). Eligible for No-Show auto-release."
            ),
        )


class RetentionPolicyStrategy:
    """BR-08: Prevent hard deletion before >= 365 days post-closure."""

    def ensure_deletable(self, retain_until: datetime, now: datetime, archive_code: str) -> None:
        if now < retain_until:
            days_remaining = (retain_until - now).days + 1
            raise RetentionViolationError(
                f"Archive '{archive_code}' is protected by BR-08 (>= 1-year retention). "
                f"Deletion blocked until {retain_until.date().isoformat()} "
                f"({days_remaining} day(s) remaining).",
                details={
                    "archive_code": archive_code,
                    "retain_until": retain_until.isoformat(),
                    "days_remaining": days_remaining,
                },
            )
