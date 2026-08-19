from datetime import date

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.db.database import SessionLocal

import uuid
from datetime import date

import pytest
from sqlalchemy import text

from app.db.database import SessionLocal


@pytest.fixture
def approval_dependencies():
    """
    Creates isolated database records required for approval-stage tests.

    Test data uses unique identifiers so repeated test runs do not
    collide with previous failed runs.
    """

    db = SessionLocal()

    suffix = uuid.uuid4().hex[:10]

    faculty_type_id = None
    employee_id = None
    user_id = None
    session_id = None
    attendance_id = None
    version_id = None

    try:
        # ---------------------------------------------------------
        # Faculty type
        # ---------------------------------------------------------
        faculty_type_id = db.execute(
            text(
                """
                INSERT INTO faculty_types
                    (name, can_be_mod, is_active)
                VALUES
                    (:name, :can_be_mod, :is_active)
                RETURNING id
                """
            ),
            {
                "name": f"Approval Test Faculty {suffix}",
                "can_be_mod": False,
                "is_active": True,
            },
        ).scalar_one()

        # ---------------------------------------------------------
        # Employee
        # ---------------------------------------------------------
        employee_id = db.execute(
            text(
                """
                INSERT INTO employees
                    (
                        employee_code,
                        name,
                        faculty_type_id,
                        is_active
                    )
                VALUES
                    (
                        :employee_code,
                        :name,
                        :faculty_type_id,
                        :is_active
                    )
                RETURNING id
                """
            ),
            {
                "employee_code": f"APPROVAL_TEST_EMP_{suffix}",
                "name": f"Approval Test Employee {suffix}",
                "faculty_type_id": faculty_type_id,
                "is_active": True,
            },
        ).scalar_one()

        # ---------------------------------------------------------
        # User
        # ---------------------------------------------------------
        user_id = db.execute(
            text(
                """
                INSERT INTO users
                    (
                        username,
                        password_hash,
                        display_name,
                        employee_id,
                        is_active
                    )
                VALUES
                    (
                        :username,
                        :password_hash,
                        :display_name,
                        :employee_id,
                        :is_active
                    )
                RETURNING id
                """
            ),
            {
                "username": f"approval_test_user_{suffix}",
                "password_hash": "test_hash",
                "display_name": f"Approval Test User {suffix}",
                "employee_id": employee_id,
                "is_active": True,
            },
        ).scalar_one()

        # ---------------------------------------------------------
        # Attendance session
        # ---------------------------------------------------------
        session_id = db.execute(
            text(
                """
                INSERT INTO attendance_sessions
                    (
                        name,
                        code,
                        day_type,
                        display_order,
                        is_active
                    )
                VALUES
                    (
                        :name,
                        :code,
                        :day_type,
                        :display_order,
                        :is_active
                    )
                RETURNING id
                """
            ),
            {
                "name": f"Approval Test Session {suffix}",
                "code": f"APPROVAL_TEST_{suffix}",
                "day_type": "WEEKDAY",
                "display_order": 99,
                "is_active": True,
            },
        ).scalar_one()

        # ---------------------------------------------------------
        # Attendance
        # ---------------------------------------------------------
        attendance_id = db.execute(
            text(
                """
                INSERT INTO attendance
                    (
                        attendance_date,
                        attendance_session_id,
                        writer_id
                    )
                VALUES
                    (
                        :attendance_date,
                        :attendance_session_id,
                        :writer_id
                    )
                RETURNING id
                """
            ),
            {
                "attendance_date": date(2099, 1, 1),
                "attendance_session_id": session_id,
                "writer_id": user_id,
            },
        ).scalar_one()

        # ---------------------------------------------------------
        # Attendance version
        # ---------------------------------------------------------
        version_id = db.execute(
            text(
                """
                INSERT INTO attendance_versions
                    (
                        attendance_id,
                        version_number,
                        written_by,
                        content_hash
                    )
                VALUES
                    (
                        :attendance_id,
                        :version_number,
                        :written_by,
                        :content_hash
                    )
                RETURNING id
                """
            ),
            {
                "attendance_id": attendance_id,
                "version_number": 1,
                "written_by": user_id,
                "content_hash": f"approval_test_hash_v1_{suffix}",
            },
        ).scalar_one()

        db.commit()

        yield {
            "db": db,
            "user_id": user_id,
            "attendance_id": attendance_id,
            "version_id": version_id,
        }

    finally:
        # ---------------------------------------------------------
        # Always recover from a failed transaction first.
        # ---------------------------------------------------------
        db.rollback()

        # ---------------------------------------------------------
        # Delete child records first.
        # ---------------------------------------------------------
        if version_id is not None:
            db.execute(
                text(
                    """
                    DELETE FROM attendance_approval_stages
                    WHERE attendance_version_id = :version_id
                    """
                ),
                {"version_id": version_id},
            )

        # ---------------------------------------------------------
        # Delete attendance versions.
        # ---------------------------------------------------------
        if version_id is not None:
            db.execute(
                text(
                    """
                    DELETE FROM attendance_versions
                    WHERE id = :version_id
                    """
                ),
                {"version_id": version_id},
            )

        # ---------------------------------------------------------
        # Delete attendance.
        # ---------------------------------------------------------
        if attendance_id is not None:
            db.execute(
                text(
                    """
                    DELETE FROM attendance
                    WHERE id = :attendance_id
                    """
                ),
                {"attendance_id": attendance_id},
            )

        # ---------------------------------------------------------
        # Delete session.
        # ---------------------------------------------------------
        if session_id is not None:
            db.execute(
                text(
                    """
                    DELETE FROM attendance_sessions
                    WHERE id = :session_id
                    """
                ),
                {"session_id": session_id},
            )

        # ---------------------------------------------------------
        # Delete user.
        # ---------------------------------------------------------
        if user_id is not None:
            db.execute(
                text(
                    """
                    DELETE FROM users
                    WHERE id = :user_id
                    """
                ),
                {"user_id": user_id},
            )

        # ---------------------------------------------------------
        # Delete employee.
        # ---------------------------------------------------------
        if employee_id is not None:
            db.execute(
                text(
                    """
                    DELETE FROM employees
                    WHERE id = :employee_id
                    """
                ),
                {"employee_id": employee_id},
            )

        # ---------------------------------------------------------
        # Delete faculty type.
        # ---------------------------------------------------------
        if faculty_type_id is not None:
            db.execute(
                text(
                    """
                    DELETE FROM faculty_types
                    WHERE id = :faculty_type_id
                    """
                ),
                {"faculty_type_id": faculty_type_id},
            )

        db.commit()
        db.close()

def test_valid_fixed_approval_stage_is_accepted(approval_dependencies):
    db = approval_dependencies["db"]
    version_id = approval_dependencies["version_id"]

    db.execute(
        text(
            """
            INSERT INTO attendance_approval_stages
                (
                    attendance_version_id,
                    stage,
                    status
                )
            VALUES
                (
                    :version_id,
                    'FIXED',
                    'PENDING'
                )
            """
        ),
        {"version_id": version_id},
    )

    db.commit()

    result = db.execute(
        text(
            """
            SELECT stage, status
            FROM attendance_approval_stages
            WHERE attendance_version_id = :version_id
            """
        ),
        {"version_id": version_id},
    ).one()

    assert result.stage == "FIXED"
    assert result.status == "PENDING"


def test_all_four_approval_stages_can_exist_for_one_version(
    approval_dependencies,
):
    db = approval_dependencies["db"]
    version_id = approval_dependencies["version_id"]

    stages = [
        "FIXED",
        "MOD",
        "VP",
        "PRINCIPAL",
    ]

    for stage in stages:
        db.execute(
            text(
                """
                INSERT INTO attendance_approval_stages
                    (
                        attendance_version_id,
                        stage,
                        status
                    )
                VALUES
                    (
                        :version_id,
                        :stage,
                        'NOT_STARTED'
                    )
                """
            ),
            {
                "version_id": version_id,
                "stage": stage,
            },
        )

    db.commit()

    count = db.execute(
        text(
            """
            SELECT COUNT(*)
            FROM attendance_approval_stages
            WHERE attendance_version_id = :version_id
            """
        ),
        {"version_id": version_id},
    ).scalar_one()

    assert count == 4


def test_duplicate_stage_for_same_version_is_rejected(
    approval_dependencies,
):
    db = approval_dependencies["db"]
    version_id = approval_dependencies["version_id"]

    db.execute(
        text(
            """
            INSERT INTO attendance_approval_stages
                (
                    attendance_version_id,
                    stage,
                    status
                )
            VALUES
                (
                    :version_id,
                    'MOD',
                    'PENDING'
                )
            """
        ),
        {"version_id": version_id},
    )

    db.commit()

    with pytest.raises(IntegrityError):
        db.execute(
            text(
                """
                INSERT INTO attendance_approval_stages
                    (
                        attendance_version_id,
                        stage,
                        status
                    )
                VALUES
                    (
                        :version_id,
                        'MOD',
                        'PENDING'
                    )
                """
            ),
            {"version_id": version_id},
        )

        db.commit()

    db.rollback()


def test_same_stage_is_allowed_for_different_versions(
    approval_dependencies,
):
    db = approval_dependencies["db"]
    attendance_id = approval_dependencies["attendance_id"]
    user_id = approval_dependencies["user_id"]
    version_id_1 = approval_dependencies["version_id"]

    version_id_2 = db.execute(
        text(
            """
            INSERT INTO attendance_versions
                (
                    attendance_id,
                    version_number,
                    written_by,
                    content_hash
                )
            VALUES
                (
                    :attendance_id,
                    2,
                    :written_by,
                    :content_hash
                )
            RETURNING id
            """
        ),
        {
            "attendance_id": attendance_id,
            "written_by": user_id,
            "content_hash": "approval_test_hash_v2",
        },
    ).scalar_one()

    db.execute(
        text(
            """
            INSERT INTO attendance_approval_stages
                (
                    attendance_version_id,
                    stage,
                    status
                )
            VALUES
                (
                    :version_id,
                    'FIXED',
                    'PENDING'
                )
            """
        ),
        {"version_id": version_id_1},
    )

    db.execute(
        text(
            """
            INSERT INTO attendance_approval_stages
                (
                    attendance_version_id,
                    stage,
                    status
                )
            VALUES
                (
                    :version_id,
                    'FIXED',
                    'PENDING'
                )
            """
        ),
        {"version_id": version_id_2},
    )

    db.commit()

    count = db.execute(
        text(
            """
            SELECT COUNT(*)
            FROM attendance_approval_stages
            WHERE stage = 'FIXED'
              AND attendance_version_id IN (:version_id_1, :version_id_2)
            """
        ),
        {
            "version_id_1": version_id_1,
            "version_id_2": version_id_2,
        },
    ).scalar_one()

    assert count == 2

    db.execute(
    text(
        """
        DELETE FROM attendance_approval_stages
        WHERE attendance_version_id = :version_id
        """
    ),
    {"version_id": version_id_2},
)
    db.execute(
    text(
        """
        DELETE FROM attendance_versions
        WHERE id = :version_id
        """
    ),
    {"version_id": version_id_2},
    )


    db.commit()


def test_fixed_stage_can_have_no_assigned_user(
    approval_dependencies,
):
    db = approval_dependencies["db"]
    version_id = approval_dependencies["version_id"]

    db.execute(
        text(
            """
            INSERT INTO attendance_approval_stages
                (
                    attendance_version_id,
                    stage,
                    status,
                    assigned_to
                )
            VALUES
                (
                    :version_id,
                    'FIXED',
                    'PENDING',
                    NULL
                )
            """
        ),
        {"version_id": version_id},
    )

    db.commit()

    assigned_to = db.execute(
        text(
            """
            SELECT assigned_to
            FROM attendance_approval_stages
            WHERE attendance_version_id = :version_id
              AND stage = 'FIXED'
            """
        ),
        {"version_id": version_id},
    ).scalar_one()

    assert assigned_to is None


def test_invalid_attendance_version_is_rejected(approval_dependencies):
    db = approval_dependencies["db"]

    with pytest.raises(IntegrityError):
        db.execute(
            text(
                """
                INSERT INTO attendance_approval_stages
                    (
                        attendance_version_id,
                        stage,
                        status
                    )
                VALUES
                    (
                        999999999,
                        'FIXED',
                        'PENDING'
                    )
                """
            )
        )

        db.commit()

    db.rollback()


def test_invalid_assigned_user_is_rejected(approval_dependencies):
    db = approval_dependencies["db"]
    version_id = approval_dependencies["version_id"]

    with pytest.raises(IntegrityError):
        db.execute(
            text(
                """
                INSERT INTO attendance_approval_stages
                    (
                        attendance_version_id,
                        stage,
                        status,
                        assigned_to
                    )
                VALUES
                    (
                        :version_id,
                        'MOD',
                        'PENDING',
                        999999999
                    )
                """
            ),
            {"version_id": version_id},
        )

        db.commit()

    db.rollback()


def test_approval_stage_timestamps_can_be_stored(
    approval_dependencies,
):
    db = approval_dependencies["db"]
    version_id = approval_dependencies["version_id"]

    db.execute(
        text(
            """
            INSERT INTO attendance_approval_stages
                (
                    attendance_version_id,
                    stage,
                    status,
                    started_at,
                    deadline_at,
                    decided_at
                )
            VALUES
                (
                    :version_id,
                    'MOD',
                    'APPROVED',
                    CURRENT_TIMESTAMP,
                    CURRENT_TIMESTAMP + INTERVAL '1 hour',
                    CURRENT_TIMESTAMP
                )
            """
        ),
        {"version_id": version_id},
    )

    db.commit()

    result = db.execute(
        text(
            """
            SELECT started_at, deadline_at, decided_at
            FROM attendance_approval_stages
            WHERE attendance_version_id = :version_id
              AND stage = 'MOD'
            """
        ),
        {"version_id": version_id},
    ).one()

    assert result.started_at is not None
    assert result.deadline_at is not None
    assert result.decided_at is not None