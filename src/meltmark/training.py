"""Training and competency: courses that certify a skill for a
validity window, training records per employee, and the competency
requirements each operation demands.

Where a requirement exists for an operation, expired or missing
training blocks sign-off. The named employee is attribution recorded
in the audit trail, not authentication."""

from datetime import timedelta
from typing import Any

from meltmark import crew, specs, transitions
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import (
    clean_code,
    clean_text,
    date_or_today,
    parse_date,
    require_positive,
)


def create_course(
    store: Store,
    actor: str | None,
    code: str,
    title: str,
    skill: str,
    validity_days: int,
    provider: str = "",
) -> dict[str, Any]:
    code = clean_code(code, "course code")
    title = clean_text(title, "course title")
    skill = specs.check_member(skill, specs.SKILLS, "skill")
    require_positive(validity_days, "validity days")
    with store.audited(actor, "create", "training_course", code) as entry:
        entry.detail = f"{skill} validity={validity_days}d"
        store.insert_unique(
            "INSERT INTO training_courses (code, title, skill, validity_days, "
            "provider, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (code, title, skill, validity_days, provider.strip(), entry.actor, utc_now()),
            "training course",
            code,
        )
    return get_course(store, code)


def get_course(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT * FROM training_courses WHERE code = ?", code, "training course", "course code"
    )


def list_courses(
    store: Store, skill: str | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    return store.filtered(
        "SELECT * FROM training_courses",
        [
            specs.member_filter("skill = ?", skill, specs.SKILLS, "skill"),
            specs.member_filter("status = ?", status, specs.COURSE_STATUSES, "status"),
        ],
        "skill, code",
    )


def set_course_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    status = specs.check_member(status, specs.COURSE_STATUSES, "status")
    return transitions.change_status(
        store, actor, "training_course", code, "training_courses", "course",
        get_course, status, final=("retired",),
    )  # fmt: skip


def record_training(
    store: Store,
    actor: str | None,
    code: str,
    employee_code: str,
    course_code: str,
    completed_on: str | None = None,
    result: str = "pass",
    score_bp: int | None = None,
    trainer: str = "",
) -> dict[str, Any]:
    """Record one employee completing a course. A pass certifies
    until completed_on + validity; a fail certifies nothing and is
    kept so the gap is visible, not hidden."""
    code = clean_code(code, "training record code")
    result = specs.check_member(result, specs.TRAINING_RESULTS, "result")
    if score_bp is not None and not 0 <= score_bp <= 10_000:
        raise ValidationError(f"score must be 0..10000 bp, got {score_bp}")
    day = parse_date(date_or_today(completed_on, "completed on"), "completed on")
    with store.audited(actor, "record_training", "employee", employee_code) as entry:
        employee = crew.get_employee(store, employee_code)
        course = get_course(store, course_code)
        if course["status"] != "active":
            raise ConflictError(f"course {course['code']} is {course['status']}")
        expires = day + timedelta(days=int(course["validity_days"])) if result == "pass" else None
        entry.code = employee["code"]
        entry.detail = (
            f"{course['code']} {result} expires={expires.isoformat() if expires else '-'}"
        )
        store.insert_unique(
            "INSERT INTO training_records (code, employee_id, course_id, completed_on, "
            "expires_on, result, score_bp, trainer, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, employee["id"], course["id"], day.isoformat(),
                expires.isoformat() if expires else None, result, score_bp,
                trainer.strip(), entry.actor, utc_now(),
            ),
            "training record",
            code,
        )  # fmt: skip
    return get_training_record(store, code)


def get_training_record(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT r.*, e.code AS employee_code, c.code AS course_code, c.skill "
        "FROM training_records r JOIN employees e ON e.id = r.employee_id "
        "JOIN training_courses c ON c.id = r.course_id WHERE r.code = ?",
        code,
        "training record",
        "training record code",
    )
