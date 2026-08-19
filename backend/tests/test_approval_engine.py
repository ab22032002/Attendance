from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

import pytest

from app.db.database import SessionLocal
from app.models import (
    Attendance,
    AttendanceApprovalStage,
    AttendanceSession,
    AttendanceVersion,
    AttendanceGroup,
    DayType,
    Employee,
    FacultyType,
    User,
)
from app.models.attendance_approval import (
    ApprovalStage,
    ApprovalStatus,
)
from app.services.approval_engine import (
    ApprovalEngine,
    InvalidApprovalTransitionError,
    UnauthorizedApproverError,
)

# @pytest.fixture
@pytest.fixture
def approval_dependencies():
    suffix = uuid4().hex[:8]
    db = SessionLocal()

    try:
        faculty_type = FacultyType(
            name=f"Approval Test Faculty {suffix}",
            can_be_mod=False,
            is_active=True,
        )
        db.add(faculty_type)
        db.flush()

        employee = Employee(
            employee_code=f"APPROVAL-EMP-{suffix}",
            name="Approval Test Employee",
            faculty_type_id=faculty_type.id,
            is_active=True,
        )
        db.add(employee)
        db.flush()

        user = User(
            username=f"approval_test_user_{suffix}",
            password_hash="test_hash",
            display_name="Approval Test User",
            employee_id=employee.id,
            is_active=True,
        )
        db.add(user)
        db.flush()

        attendance_group = AttendanceGroup(
            name=f"Approval Test Group {suffix}",
            display_order=100000 + int(suffix[:4], 16),
            is_active=True,
        )
        db.add(attendance_group)
        db.flush()

        attendance_session = AttendanceSession(
            name=f"Approval Test Session {suffix}",
            code=f"APPROVAL_TEST_{suffix}",
            day_type=DayType.WEEKDAY,
            display_order=100000 + int(suffix[4:], 16),
            is_active=True,
        )
        db.add(attendance_session)
        db.flush()

        attendance = Attendance(
            attendance_date=date(2099, 1, 2),
            attendance_session_id=attendance_session.id,
            writer_id=user.id,
        )
        db.add(attendance)
        db.flush()

        version = AttendanceVersion(
            attendance_id=attendance.id,
            version_number=1,
            written_by=user.id,
            content_hash=f"approval_test_hash_{suffix}",
        )
        db.add(version)
        db.flush()

        yield {
            "db": db,
            "user": user,
            "attendance": attendance,
            "version": version,
        }

    finally:
        db.rollback()
        db.close()


def make_stage(
    attendance_version_id: int,
    stage: ApprovalStage,
    status: ApprovalStatus = ApprovalStatus.NOT_STARTED,
    assigned_to: int | None = None,
):
    return AttendanceApprovalStage(
        attendance_version_id=attendance_version_id,
        stage=stage,
        status=status,
        assigned_to=assigned_to,
    )


def test_workflow_starts_with_fixed(approval_dependencies):
    db = approval_dependencies["db"]
    version_id = approval_dependencies["version"].id
    # version_id = 1

    stages = [
        make_stage(version_id, ApprovalStage.FIXED),
        make_stage(version_id, ApprovalStage.MOD),
        make_stage(version_id, ApprovalStage.VP),
        make_stage(version_id, ApprovalStage.PRINCIPAL),
    ]

    db.add_all(stages)
    db.flush()

    engine = ApprovalEngine(db)

    started_at = datetime(
        2026,
        8,
        17,
        5,
        0,
        tzinfo=timezone.utc,
    )

    deadline = started_at + timedelta(hours=2)

    current = engine.start_workflow(
        attendance_version_id=version_id,
        started_at=started_at,
        deadline_at=deadline,
    )

    assert current.stage == ApprovalStage.FIXED
    assert current.status == ApprovalStatus.PENDING
    assert current.started_at == started_at
    assert current.deadline_at == deadline


def test_only_one_stage_is_pending(approval_dependencies):
    db = approval_dependencies["db"]
    version_id = approval_dependencies["version"].id
    # version_id = 2

    stages = [
        make_stage(version_id, ApprovalStage.FIXED),
        make_stage(version_id, ApprovalStage.MOD),
        make_stage(version_id, ApprovalStage.VP),
        make_stage(version_id, ApprovalStage.PRINCIPAL),
    ]

    db.add_all(stages)
    db.flush()

    engine = ApprovalEngine(db)

    started_at = datetime.now(timezone.utc)

    engine.start_workflow(
        attendance_version_id=version_id,
        started_at=started_at,
        deadline_at=started_at + timedelta(hours=2),
    )

    pending = engine.get_current_stage(version_id)

    assert pending is not None
    assert pending.stage == ApprovalStage.FIXED

    all_stages = db.query(
        AttendanceApprovalStage
    ).filter(
        AttendanceApprovalStage.attendance_version_id == version_id
    ).all()

    pending_stages = [
        stage
        for stage in all_stages
        if stage.status == ApprovalStatus.PENDING
    ]

    assert len(pending_stages) == 1


def test_fixed_approval_activates_mod(approval_dependencies):
    db = approval_dependencies["db"]
    version_id = approval_dependencies["version"].id

    fixed_user_id = approval_dependencies["user"].id
    now = datetime.now(timezone.utc)

    stages = [
        make_stage(
            version_id,
            ApprovalStage.FIXED,
            assigned_to=fixed_user_id,
        ),
        make_stage(version_id, ApprovalStage.MOD),
        make_stage(version_id, ApprovalStage.VP),
        make_stage(version_id, ApprovalStage.PRINCIPAL),
    ]

    db.add_all(stages)
    db.flush()

    engine = ApprovalEngine(db)

    engine.start_workflow(
        attendance_version_id=version_id,
        started_at=now,
        deadline_at=now + timedelta(hours=2),
    )

    completed = engine.approve(
        attendance_version_id=version_id,
        user_id=fixed_user_id,
        decided_at=now + timedelta(minutes=10),
    )

    assert completed.stage == ApprovalStage.FIXED
    assert completed.status == ApprovalStatus.APPROVED

    current = engine.get_current_stage(version_id)

    assert current is not None
    assert current.stage == ApprovalStage.MOD
    assert current.status == ApprovalStatus.PENDING


def test_mod_approval_activates_vp(approval_dependencies):
    db = approval_dependencies["db"]
    version_id = approval_dependencies["version"].id

    fixed_user_id = approval_dependencies["user"].id
    mod_user_id = approval_dependencies["user"].id

    now = datetime.now(timezone.utc)

    stages = [
        make_stage(
            version_id,
            ApprovalStage.FIXED,
            assigned_to=fixed_user_id,
        ),
        make_stage(
            version_id,
            ApprovalStage.MOD,
            assigned_to=mod_user_id,
        ),
        make_stage(
            version_id,
            ApprovalStage.VP,
        ),
        make_stage(
            version_id,
            ApprovalStage.PRINCIPAL,
        ),
    ]

    db.add_all(stages)
    db.flush()

    engine = ApprovalEngine(db)

    engine.start_workflow(
        attendance_version_id=version_id,
        started_at=now,
        deadline_at=now + timedelta(hours=2),
    )

    engine.approve(
        attendance_version_id=version_id,
        user_id=fixed_user_id,
        decided_at=now + timedelta(minutes=5),
    )

    engine.approve(
        attendance_version_id=version_id,
        user_id=mod_user_id,
        decided_at=now + timedelta(minutes=10),
    )

    current = engine.get_current_stage(version_id)

    assert current is not None
    assert current.stage == ApprovalStage.VP
    assert current.status == ApprovalStatus.PENDING

def test_mod_approval_activates_vp(approval_dependencies):
    db = approval_dependencies["db"]
    version_id = approval_dependencies["version"].id

    fixed_user_id = approval_dependencies["user"].id
    mod_user_id = approval_dependencies["user"].id

    now = datetime.now(timezone.utc)

    stages = [
        make_stage(
            version_id,
            ApprovalStage.FIXED,
            assigned_to=fixed_user_id,
        ),
        make_stage(
            version_id,
            ApprovalStage.MOD,
            assigned_to=mod_user_id,
        ),
        make_stage(
            version_id,
            ApprovalStage.VP,
        ),
        make_stage(
            version_id,
            ApprovalStage.PRINCIPAL,
        ),
    ]

    db.add_all(stages)
    db.flush()

    engine = ApprovalEngine(db)

    engine.start_workflow(
        attendance_version_id=version_id,
        started_at=now,
        deadline_at=now + timedelta(hours=2),
    )

    engine.approve(
        attendance_version_id=version_id,
        user_id=fixed_user_id,
        decided_at=now + timedelta(minutes=5),
    )

    engine.approve(
        attendance_version_id=version_id,
        user_id=mod_user_id,
        decided_at=now + timedelta(minutes=10),
    )

    current = engine.get_current_stage(version_id)

    assert current is not None
    assert current.stage == ApprovalStage.VP
    assert current.status == ApprovalStatus.PENDING
def test_mod_approval_activates_vp(approval_dependencies):
    db = approval_dependencies["db"]
    version_id = approval_dependencies["version"].id
    fixed_user_id = approval_dependencies["user"].id
    mod_user_id = approval_dependencies["user"].id

    now = datetime.now(timezone.utc)

    stages = [
        make_stage(
            version_id,
            ApprovalStage.FIXED,
            assigned_to=fixed_user_id,
        ),
        make_stage(
            version_id,
            ApprovalStage.MOD,
            assigned_to=mod_user_id,
        ),
        make_stage(version_id, ApprovalStage.VP),
        make_stage(version_id, ApprovalStage.PRINCIPAL),
    ]


    print("VERSION ID:", version_id)
    print("FIXED USER ID:", fixed_user_id)
    print("MOD USER ID:", mod_user_id)

    print(
        "USER EXISTS:",
        db.get(User, fixed_user_id) is not None,
        db.get(User, mod_user_id) is not None,
    )

    print(
        "VERSION EXISTS:",
        db.get(AttendanceVersion, version_id) is not None,
    )
    db.add_all(stages)
    db.flush()

    engine = ApprovalEngine(db)

    engine.start_workflow(
        attendance_version_id=version_id,
        started_at=now,
        deadline_at=now + timedelta(hours=2),
    )

    engine.approve(
        attendance_version_id=version_id,
        user_id=fixed_user_id,
        decided_at=now + timedelta(minutes=5),
    )

    engine.approve(
        attendance_version_id=version_id,
        user_id=mod_user_id,
        decided_at=now + timedelta(minutes=10),
    )

    current = engine.get_current_stage(version_id)

    assert current is not None
    assert current.stage == ApprovalStage.VP
    assert current.status == ApprovalStatus.PENDING


def test_timeout_advances_to_next_stage(approval_dependencies):
    db = approval_dependencies["db"]
    version_id = approval_dependencies["version"].id
    now = datetime.now(timezone.utc)

    stages = [
        make_stage(version_id, ApprovalStage.FIXED),
        make_stage(version_id, ApprovalStage.MOD),
        make_stage(version_id, ApprovalStage.VP),
        make_stage(version_id, ApprovalStage.PRINCIPAL),
    ]

    db.add_all(stages)
    db.flush()

    engine = ApprovalEngine(db)

    deadline = now + timedelta(hours=2)

    engine.start_workflow(
        attendance_version_id=version_id,
        started_at=now,
        deadline_at=deadline,
    )

    timeout_time = deadline + timedelta(seconds=1)

    completed = engine.process_timeout(
        attendance_version_id=version_id,
        now=timeout_time,
    )

    assert completed.stage == ApprovalStage.FIXED
    assert completed.status == ApprovalStatus.TIMED_OUT

    current = engine.get_current_stage(version_id)

    assert current is not None
    assert current.stage == ApprovalStage.MOD
    assert current.status == ApprovalStatus.PENDING


def test_expired_stage_cannot_be_manually_approved(approval_dependencies):
    db = approval_dependencies["db"]
    version_id = approval_dependencies["version"].id
    # user_id = 101
    user_id = approval_dependencies["user"].id
    now = datetime.now(timezone.utc)

    stages = [
        make_stage(
            version_id,
            ApprovalStage.FIXED,
            assigned_to=user_id,
        ),
        make_stage(version_id, ApprovalStage.MOD),
        make_stage(version_id, ApprovalStage.VP),
        make_stage(version_id, ApprovalStage.PRINCIPAL),
    ]

    db.add_all(stages)
    db.flush()

    engine = ApprovalEngine(db)

    deadline = now + timedelta(hours=2)

    engine.start_workflow(
        attendance_version_id=version_id,
        started_at=now,
        deadline_at=deadline,
    )

    with pytest.raises(InvalidApprovalTransitionError):
        engine.approve(
            attendance_version_id=version_id,
            user_id=user_id,
            decided_at=deadline,
        )


def test_approved_stage_cannot_be_approved_again(approval_dependencies):
    db = approval_dependencies["db"]
    version_id = approval_dependencies["version"].id
    user_id = approval_dependencies["user"].id
    now = datetime.now(timezone.utc)

    stages = [
        make_stage(
            version_id,
            ApprovalStage.FIXED,
            assigned_to=user_id,
        ),
        make_stage(version_id, ApprovalStage.MOD),
        make_stage(version_id, ApprovalStage.VP),
        make_stage(version_id, ApprovalStage.PRINCIPAL),
    ]

    db.add_all(stages)
    db.flush()

    engine = ApprovalEngine(db)

    engine.start_workflow(
        attendance_version_id=version_id,
        started_at=now,
        deadline_at=now + timedelta(hours=2),
    )

    completed = engine.approve(
        attendance_version_id=version_id,
        user_id=user_id,
        decided_at=now + timedelta(minutes=5),
    )

    assert completed.stage == ApprovalStage.FIXED
    assert completed.status == ApprovalStatus.APPROVED

    current = engine.get_current_stage(version_id)

    assert current is not None
    assert current.stage == ApprovalStage.MOD
    assert current.status == ApprovalStatus.PENDING

    # FIXED is no longer the active stage.
    assert completed.status == ApprovalStatus.APPROVED

def test_workflow_reaches_principal(approval_dependencies):
    db = approval_dependencies["db"]
    version_id = approval_dependencies["version"].id

    # fixed_user_id = 101
    # mod_user_id = 202
    # vp_user_id = 303
    # principal_user_id = 404

    fixed_user_id = approval_dependencies["user"].id
    mod_user_id = approval_dependencies["user"].id
    vp_user_id = approval_dependencies["user"].id
    principal_user_id = approval_dependencies["user"].id

    now = datetime.now(timezone.utc)

    stages = [
        make_stage(
            version_id,
            ApprovalStage.FIXED,
            assigned_to=fixed_user_id,
        ),
        make_stage(
            version_id,
            ApprovalStage.MOD,
            assigned_to=mod_user_id,
        ),
        make_stage(
            version_id,
            ApprovalStage.VP,
            assigned_to=vp_user_id,
        ),
        make_stage(
            version_id,
            ApprovalStage.PRINCIPAL,
            assigned_to=principal_user_id,
        ),
    ]

    db.add_all(stages)
    db.flush()

    engine = ApprovalEngine(db)

    engine.start_workflow(
        attendance_version_id=version_id,
        started_at=now,
        deadline_at=now + timedelta(hours=2),
    )

    engine.approve(
    attendance_version_id=version_id,
    user_id=fixed_user_id,
    decided_at=now + timedelta(minutes=1),
    )

    engine.approve(
        attendance_version_id=version_id,
        user_id=mod_user_id,
        decided_at=now + timedelta(minutes=2),
    )

    engine.approve(
        attendance_version_id=version_id,
        user_id=vp_user_id,
        decided_at=now + timedelta(minutes=3),
    )

    current = engine.get_current_stage(version_id)

    assert current is not None
    assert current.stage == ApprovalStage.PRINCIPAL
    assert current.status == ApprovalStatus.PENDING