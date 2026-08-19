from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError

from app.db.database import SessionLocal
from app.models import (
    Attendance,
    AttendanceEntry,
    AttendanceGroup,
    AttendanceSession,
    AttendanceVersion,
    DayType,
    Employee,
    FacultyType,
    User,
)


@pytest.fixture
def attendance_dependencies():
    db = SessionLocal()

    try:
        faculty_type = FacultyType(
            name="Test Faculty",
            can_be_mod=False,
            is_active=True,
        )
        db.add(faculty_type)
        db.flush()

        employee = Employee(
            employee_code="TEST-EMP-001",
            name="Test Employee",
            faculty_type_id=faculty_type.id,
            is_active=True,
        )
        db.add(employee)
        db.flush()

        user = User(
            username="attendance_test_user",
            password_hash="test_hash",
            display_name="Attendance Test User",
            employee_id=employee.id,
            is_active=True,
        )
        db.add(user)
        db.flush()

        group = AttendanceGroup(
            name="Test Group",
            display_order=999,
            is_active=True,
        )
        db.add(group)
        db.flush()

        session = AttendanceSession(
            name="Test Session",
            code="TEST_SESSION",
            day_type=DayType.WEEKDAY,
            display_order=999,
            is_active=True,
        )
        db.add(session)
        db.flush()

        attendance = Attendance(
            attendance_date=date(2099, 1, 1),
            attendance_session_id=session.id,
            writer_id=user.id,
        )
        db.add(attendance)
        db.flush()

        version = AttendanceVersion(
            attendance_id=attendance.id,
            version_number=1,
            written_by=user.id,
            content_hash="test_hash_v1",
        )
        db.add(version)
        db.flush()

        yield {
            "db": db,
            "user": user,
            "group": group,
            "attendance": attendance,
            "version": version,
        }

    finally:
        db.rollback()
        db.close()


def test_valid_attendance_entry_is_accepted(attendance_dependencies):
    db = attendance_dependencies["db"]
    version = attendance_dependencies["version"]
    group = attendance_dependencies["group"]

    entry = AttendanceEntry(
        attendance_version_id=version.id,
        attendance_group_id=group.id,
        total=100,
        present=80,
        leave=10,
        sick=5,
        ex=3,
        staff=2,
    )

    db.add(entry)
    db.flush()

    assert entry.id is not None


def test_invalid_total_is_rejected(attendance_dependencies):
    db = attendance_dependencies["db"]
    version = attendance_dependencies["version"]
    group = attendance_dependencies["group"]

    entry = AttendanceEntry(
        attendance_version_id=version.id,
        attendance_group_id=group.id,
        total=100,
        present=80,
        leave=10,
        sick=5,
        ex=3,
        staff=3,
    )

    db.add(entry)

    with pytest.raises(IntegrityError):
        db.flush()

    db.rollback()


def test_negative_attendance_value_is_rejected(attendance_dependencies):
    db = attendance_dependencies["db"]
    version = attendance_dependencies["version"]
    group = attendance_dependencies["group"]

    entry = AttendanceEntry(
        attendance_version_id=version.id,
        attendance_group_id=group.id,
        total=100,
        present=-1,
        leave=10,
        sick=5,
        ex=3,
        staff=83,
    )

    db.add(entry)

    with pytest.raises(IntegrityError):
        db.flush()

    db.rollback()


def test_duplicate_group_in_same_version_is_rejected(attendance_dependencies):
    db = attendance_dependencies["db"]
    version = attendance_dependencies["version"]
    group = attendance_dependencies["group"]

    first_entry = AttendanceEntry(
        attendance_version_id=version.id,
        attendance_group_id=group.id,
        total=100,
        present=80,
        leave=10,
        sick=5,
        ex=3,
        staff=2,
    )

    db.add(first_entry)
    db.flush()

    second_entry = AttendanceEntry(
        attendance_version_id=version.id,
        attendance_group_id=group.id,
        total=50,
        present=40,
        leave=5,
        sick=2,
        ex=2,
        staff=1,
    )

    db.add(second_entry)

    with pytest.raises(IntegrityError):
        db.flush()

    db.rollback()