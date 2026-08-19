from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

from app.models.attendance_session import DayType


class ApprovalRuleError(ValueError):
    """Raised when an approval rule cannot be resolved."""


class FixedApproverType(str, Enum):
    PET = "PET"
    MUSIC_TEACHER = "MUSIC_TEACHER"


@dataclass(frozen=True)
class ApprovalTiming:
    """
    V1 approval timing configuration.

    Attendance report:
        scheduled time + 3 hours

    Approval:
        posted time + 2 hours

    Final deadline:
        whichever comes first.
    """

    attendance_window_hours: int = 3
    approval_window_hours: int = 2

    def calculate_final_deadline(
        self,
        scheduled_at: datetime,
        posted_at: datetime,
    ) -> datetime:
        attendance_deadline = (
            scheduled_at
            + timedelta(hours=self.attendance_window_hours)
        )

        approval_deadline = (
            posted_at
            + timedelta(hours=self.approval_window_hours)
        )

        return min(
            attendance_deadline,
            approval_deadline,
        )


@dataclass(frozen=True)
class FixedApprovalRule:
    """
    Defines the fixed approver configuration for an attendance session.
    """

    approver_type: FixedApproverType
    allow_either: bool


# ---------------------------------------------------------------------------
# V1 fixed approval rules
# ---------------------------------------------------------------------------

FIXED_APPROVAL_RULES: dict[str, FixedApprovalRule] = {
    # Session 1 - Morning PET
    "MORNING_PET": FixedApprovalRule(
        approver_type=FixedApproverType.PET,
        allow_either=True,
    ),

    # Session 2 - Morning Assembly
    "MORNING_ASSEMBLY": FixedApprovalRule(
        approver_type=FixedApproverType.MUSIC_TEACHER,
        allow_either=False,
    ),

    # Session 3 - Evening Games
    "EVENING_GAMES": FixedApprovalRule(
        approver_type=FixedApproverType.PET,
        allow_either=True,
    ),

    # Session 4 - Evening Assembly
    "EVENING_ASSEMBLY": FixedApprovalRule(
        approver_type=FixedApproverType.MUSIC_TEACHER,
        allow_either=False,
    ),
}


def get_fixed_approval_rule(
    session_code: str,
) -> FixedApprovalRule:
    """
    Return the V1 fixed approver rule for a session.

    Raises:
        ApprovalRuleError:
            If the session has no configured fixed approval rule.
    """

    try:
        return FIXED_APPROVAL_RULES[session_code]
    except KeyError as exc:
        raise ApprovalRuleError(
            f"No fixed approval rule configured for session "
            f"'{session_code}'."
        ) from exc


def calculate_final_deadline(
    scheduled_at: datetime,
    posted_at: datetime,
) -> datetime:
    """
    Calculate the absolute V1 approval deadline.

    The deadline is the earlier of:

        scheduled_at + 3 hours
        posted_at + 2 hours
    """

    timing = ApprovalTiming()

    return timing.calculate_final_deadline(
        scheduled_at=scheduled_at,
        posted_at=posted_at,
    )