from datetime import datetime, timedelta, timezone

import pytest

from app.services.approval_rules import (
    ApprovalRuleError,
    FixedApproverType,
    calculate_final_deadline,
    get_fixed_approval_rule,
)


def test_morning_pet_uses_pet_approvers():
    rule = get_fixed_approval_rule("MORNING_PET")

    assert rule.approver_type == FixedApproverType.PET
    assert rule.allow_either is True


def test_evening_games_uses_pet_approvers():
    rule = get_fixed_approval_rule("EVENING_GAMES")

    assert rule.approver_type == FixedApproverType.PET
    assert rule.allow_either is True


def test_morning_assembly_uses_music_teacher():
    rule = get_fixed_approval_rule("MORNING_ASSEMBLY")

    assert rule.approver_type == FixedApproverType.MUSIC_TEACHER
    assert rule.allow_either is False


def test_evening_assembly_uses_music_teacher():
    rule = get_fixed_approval_rule("EVENING_ASSEMBLY")

    assert rule.approver_type == FixedApproverType.MUSIC_TEACHER
    assert rule.allow_either is False


def test_unknown_session_has_no_approval_rule():
    with pytest.raises(ApprovalRuleError):
        get_fixed_approval_rule("UNKNOWN_SESSION")


def test_approval_deadline_is_two_hours_after_posting_when_earlier():
    scheduled_at = datetime(
        2026,
        8,
        16,
        5,
        0,
        tzinfo=timezone.utc,
    )

    posted_at = scheduled_at

    deadline = calculate_final_deadline(
        scheduled_at=scheduled_at,
        posted_at=posted_at,
    )

    assert deadline == datetime(
        2026,
        8,
        16,
        7,
        0,
        tzinfo=timezone.utc,
    )


def test_attendance_deadline_limits_late_submission():
    scheduled_at = datetime(
        2026,
        8,
        16,
        5,
        0,
        tzinfo=timezone.utc,
    )

    posted_at = datetime(
        2026,
        8,
        16,
        6,
        30,
        tzinfo=timezone.utc,
    )

    deadline = calculate_final_deadline(
        scheduled_at=scheduled_at,
        posted_at=posted_at,
    )

    # Attendance deadline = 08:00
    # Approval deadline  = 08:30
    # Therefore final deadline = 08:00.
    assert deadline == datetime(
        2026,
        8,
        16,
        8,
        0,
        tzinfo=timezone.utc,
    )


def test_deadline_is_never_after_three_hour_attendance_window():
    scheduled_at = datetime(
        2026,
        8,
        16,
        5,
        0,
        tzinfo=timezone.utc,
    )

    posted_at = scheduled_at + timedelta(hours=2)

    deadline = calculate_final_deadline(
        scheduled_at=scheduled_at,
        posted_at=posted_at,
    )

    attendance_deadline = scheduled_at + timedelta(hours=3)

    assert deadline <= attendance_deadline