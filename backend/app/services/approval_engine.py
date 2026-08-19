from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AttendanceApprovalStage
from app.models.attendance_approval import (
    ApprovalStage,
    ApprovalStatus,
)


class ApprovalEngineError(Exception):
    """Base exception for approval workflow errors."""


class ApprovalNotFoundError(ApprovalEngineError):
    """Raised when the requested approval workflow cannot be found."""


class InvalidApprovalTransitionError(ApprovalEngineError):
    """Raised when an approval transition is not allowed."""


class UnauthorizedApproverError(ApprovalEngineError):
    """Raised when a user is not allowed to perform the approval."""


class ApprovalEngine:
    """
    V1 attendance approval state machine.

    Workflow:

        FIXED → MOD → VP → PRINCIPAL → FINAL

    APPROVE and TIMEOUT both advance the workflow.

    The engine is intentionally independent of FastAPI.
    """

    STAGE_ORDER = (
        ApprovalStage.FIXED,
        ApprovalStage.MOD,
        ApprovalStage.VP,
        ApprovalStage.PRINCIPAL,
    )

    def __init__(self, db: Session):
        self.db = db

    # ------------------------------------------------------------------
    # Current stage
    # ------------------------------------------------------------------

    def get_current_stage(
        self,
        attendance_version_id: int,
    ) -> AttendanceApprovalStage | None:
        stages = self._get_stages(attendance_version_id)

        for stage in stages:
            if stage.status == ApprovalStatus.PENDING:
                return stage

        return None

    # ------------------------------------------------------------------
    # Start workflow
    # ------------------------------------------------------------------

    def start_workflow(
        self,
        attendance_version_id: int,
        started_at: datetime,
        deadline_at: datetime,
    ) -> AttendanceApprovalStage:
        stages = self._get_stages(attendance_version_id)

        if not stages:
            raise ApprovalNotFoundError(
                f"No approval stages found for attendance version "
                f"{attendance_version_id}."
            )

        current = self.get_current_stage(attendance_version_id)

        if current is not None:
            raise InvalidApprovalTransitionError(
                "Approval workflow has already started."
            )

        fixed = self._get_stage(
            attendance_version_id,
            ApprovalStage.FIXED,
        )

        if fixed.status != ApprovalStatus.NOT_STARTED:
            raise InvalidApprovalTransitionError(
                "FIXED stage is not in NOT_STARTED state."
            )

        fixed.status = ApprovalStatus.PENDING
        fixed.started_at = started_at
        fixed.deadline_at = deadline_at

        self.db.flush()

        return fixed

    # ------------------------------------------------------------------
    # Approve
    # ------------------------------------------------------------------

    def approve(
        self,
        attendance_version_id: int,
        user_id: int,
        decided_at: datetime | None = None,
    ) -> AttendanceApprovalStage:
        now = decided_at or datetime.now(timezone.utc)

        current = self.get_current_stage(attendance_version_id)

        if current is None:
            raise InvalidApprovalTransitionError(
                "There is no pending approval stage."
            )

        self._ensure_pending(current)
        self._ensure_not_expired(current, now)
        self._ensure_user_can_approve(current, user_id)

        current.status = ApprovalStatus.APPROVED
        current.decided_at = now
        

        self._activate_next_stage(
        attendance_version_id=attendance_version_id,
        completed_stage=current,
        started_at=now,
        )

        self.db.flush()

        return current

    # ------------------------------------------------------------------
    # Timeout
    # ------------------------------------------------------------------

    def process_timeout(
        self,
        attendance_version_id: int,
        now: datetime | None = None,
    ) -> AttendanceApprovalStage:
        current_time = now or datetime.now(timezone.utc)

        current = self.get_current_stage(attendance_version_id)

        if current is None:
            raise InvalidApprovalTransitionError(
                "There is no pending approval stage."
            )

        self._ensure_pending(current)

        if current.deadline_at is None:
            raise InvalidApprovalTransitionError(
                "Pending stage has no deadline."
            )

        if current_time < current.deadline_at:
            raise InvalidApprovalTransitionError(
                "Approval stage has not reached its deadline."
            )

        current.status = ApprovalStatus.TIMED_OUT
        current.decided_at = current_time

        self._activate_next_stage(
        attendance_version_id=attendance_version_id,
        completed_stage=current,
        started_at=current_time,
    )

        self.db.flush()

        return current

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_stages(
        self,
        attendance_version_id: int,
    ) -> list[AttendanceApprovalStage]:
        result = self.db.execute(
            select(AttendanceApprovalStage)
            .where(
                AttendanceApprovalStage.attendance_version_id
                == attendance_version_id
            )
            .order_by(AttendanceApprovalStage.id)
        )

        return list(result.scalars().all())

    def _get_stage(
        self,
        attendance_version_id: int,
        stage: ApprovalStage,
    ) -> AttendanceApprovalStage:
        result = self.db.execute(
            select(AttendanceApprovalStage)
            .where(
                AttendanceApprovalStage.attendance_version_id
                == attendance_version_id,
                AttendanceApprovalStage.stage == stage,
            )
        )

        approval_stage = result.scalar_one_or_none()

        if approval_stage is None:
            raise ApprovalNotFoundError(
                f"{stage.value} stage does not exist for "
                f"attendance version {attendance_version_id}."
            )

        return approval_stage

    @staticmethod
    def _ensure_pending(
        stage: AttendanceApprovalStage,
    ) -> None:
        if stage.status != ApprovalStatus.PENDING:
            raise InvalidApprovalTransitionError(
                f"Stage {stage.stage.value} is "
                f"{stage.status.value}, not PENDING."
            )

    @staticmethod
    def _ensure_not_expired(
        stage: AttendanceApprovalStage,
        now: datetime,
    ) -> None:
        if stage.deadline_at is None:
            raise InvalidApprovalTransitionError(
                "Pending stage has no deadline."
            )

        if now >= stage.deadline_at:
            raise InvalidApprovalTransitionError(
                "Approval stage has expired. "
                "Process timeout instead."
            )

    @staticmethod
    def _ensure_user_can_approve(
        stage: AttendanceApprovalStage,
        user_id: int,
    ) -> None:
        if stage.assigned_to is not None:
            if stage.assigned_to != user_id:
                raise UnauthorizedApproverError(
                    f"User {user_id} is not assigned to "
                    f"{stage.stage.value}."
                )

    def _activate_next_stage(
    self,
    attendance_version_id: int,
    completed_stage: AttendanceApprovalStage,
    started_at: datetime,
) -> AttendanceApprovalStage | None:

        current_index = self.STAGE_ORDER.index(
            completed_stage.stage
        )

        if current_index == len(self.STAGE_ORDER) - 1:
            # PRINCIPAL completed.
            # No next approval stage.
            return None

        next_stage_type = self.STAGE_ORDER[current_index + 1]

        next_stage = self._get_stage(
            attendance_version_id,
            next_stage_type,
        )

        if next_stage.status != ApprovalStatus.NOT_STARTED:
            raise InvalidApprovalTransitionError(
                f"Next stage {next_stage_type.value} is not "
                f"NOT_STARTED."
            )

        if completed_stage.deadline_at is None:
            raise InvalidApprovalTransitionError(
                f"Completed stage {completed_stage.stage.value} "
                "has no workflow deadline."
            )

        next_stage.status = ApprovalStatus.PENDING
        next_stage.started_at = started_at

        # The original attendance workflow deadline is carried
        # through every approval stage.
        next_stage.deadline_at = completed_stage.deadline_at

        return next_stage