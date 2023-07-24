"""Training and competency: courses that certify a skill for a
validity window, training records per employee, and the competency
requirements each operation demands.

Where a requirement exists for an operation, expired or missing
training blocks sign-off. The named employee is attribution recorded
in the audit trail, not authentication."""

from datetime import timedelta
from typing import Any

from meltmark import crew, specs, transitions, units
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, require_positive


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
    day = units.parse_date(units.date_or_today(completed_on, "completed on"), "completed on")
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


def require_course_for_operation(
    store: Store, actor: str | None, code: str, operation: str, course_code: str
) -> dict[str, Any]:
    """State that an operation needs a course: from now on sign-off
    for that operation checks training currency."""
    code = clean_code(code, "requirement code")
    operation = specs.check_member(operation, specs.OPERATIONS, "operation")
    with store.audited(actor, "require_competency", "competency_requirement", code) as entry:
        course = get_course(store, course_code)
        entry.detail = f"{operation} needs {course['code']}"
        store.insert_unique(
            "INSERT INTO competency_requirements (code, operation, course_id, actor, "
            "created_at) VALUES (?, ?, ?, ?, ?)",
            (code, operation, course["id"], entry.actor, utc_now()),
            "competency requirement",
            code,
        )
    return get_requirement(store, code)


def get_requirement(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT q.*, c.code AS course_code, c.title AS course_title "
        "FROM competency_requirements q JOIN training_courses c ON c.id = q.course_id "
        "WHERE q.code = ?",
        code,
        "competency requirement",
        "requirement code",
    )


def list_requirements(store: Store, operation: str | None = None) -> list[dict[str, Any]]:
    return store.filtered(
        "SELECT q.*, c.code AS course_code, c.title AS course_title "
        "FROM competency_requirements q JOIN training_courses c ON c.id = q.course_id",
        [specs.member_filter("q.operation = ?", operation, specs.OPERATIONS, "operation")],
        "q.operation, c.code",
    )


def _latest_pass(store: Store, employee_id: int, course_id: int) -> dict[str, Any] | None:
    return store.one(
        "SELECT * FROM training_records WHERE employee_id = ? AND course_id = ? "
        "AND result = 'pass' ORDER BY completed_on DESC, id DESC LIMIT 1",
        (employee_id, course_id),
    )


def competency_status(
    store: Store, employee_code: str, operation: str, as_of: str | None = None
) -> dict[str, Any]:
    """One employee against one operation's requirements: each course
    current, expiring within 30 days, expired, or never taken."""
    operation = specs.check_member(operation, specs.OPERATIONS, "operation")
    employee = crew.get_employee(store, employee_code)
    day = units.as_of_date(as_of)
    checks = []
    for requirement in list_requirements(store, operation):
        if requirement["status"] != "active":
            continue
        record = _latest_pass(store, int(employee["id"]), int(requirement["course_id"]))
        if record is None:
            state, expires = "never_taken", None
        else:
            expires = record["expires_on"]
            expiry = units.parse_date(expires, "expires on") if expires else None
            if expiry is not None and expiry < day:
                state = "expired"
            elif expiry is not None and (expiry - day).days <= 30:
                state = "expiring_soon"
            else:
                state = "current"
        checks.append(
            {
                "course_code": requirement["course_code"],
                "state": state,
                "expires_on": expires,
            }
        )
    return {
        "employee_code": employee["code"],
        "operation": operation,
        "as_of": day.isoformat(),
        "competent": all(c["state"] in ("current", "expiring_soon") for c in checks),
        "checks": checks,
    }


def require_competency(
    store: Store, employee_code: str, operation: str, as_of: str | None = None
) -> dict[str, Any]:
    """The sign-off gate: with requirements stated for the operation,
    expired or missing training blocks. No requirements, no block."""
    status = competency_status(store, employee_code, operation, as_of)
    if status["checks"] and not status["competent"]:
        gaps = ", ".join(
            f"{c['course_code']} {c['state']}"
            for c in status["checks"]
            if c["state"] not in ("current", "expiring_soon")
        )
        raise ConflictError(
            f"employee {status['employee_code']} is not competent for {operation}: {gaps}"
        )
    return status


def competency_matrix(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Every active employee against every operation that has
    requirements: competent, or the exact gaps. The matrix is the
    answer to 'who can sign off grinding next week?'"""
    day = units.as_of_date(as_of)
    operations = sorted(
        {r["operation"] for r in list_requirements(store) if r["status"] == "active"}
    )
    employees = crew.list_employees(store, status="active")
    matrix = []
    for employee in employees:
        row: dict[str, Any] = {"employee_code": employee["code"], "operations": {}}
        for operation in operations:
            status = competency_status(store, employee["code"], operation, day.isoformat())
            row["operations"][operation] = {
                "competent": status["competent"],
                "gaps": [
                    f"{c['course_code']}:{c['state']}"
                    for c in status["checks"]
                    if c["state"] not in ("current", "expiring_soon")
                ],
            }
        matrix.append(row)
    coverage = {
        operation: sum(1 for row in matrix if row["operations"][operation]["competent"])
        for operation in operations
    }
    return {
        "as_of": day.isoformat(),
        "operations": operations,
        "employees": matrix,
        "competent_count_by_operation": coverage,
        "operations_without_cover": [op for op, n in coverage.items() if n == 0],
    }


def training_plan(store: Store, as_of: str | None = None, horizon_days: int = 90) -> dict[str, Any]:
    """Who needs training before the horizon: expired and expiring
    records for required courses, plus required courses never taken
    by active employees. Sorted by expiry so the plan is a queue."""
    require_positive(horizon_days, "horizon days")
    day = units.as_of_date(as_of)
    horizon = day + timedelta(days=horizon_days)
    required_courses = {
        r["course_code"]: r for r in list_requirements(store) if r["status"] == "active"
    }
    due: list[dict[str, Any]] = []
    for employee in crew.list_employees(store, status="active"):
        for course_code, requirement in required_courses.items():
            record = _latest_pass(store, int(employee["id"]), int(requirement["course_id"]))
            if record is None:
                due.append(
                    {
                        "employee_code": employee["code"],
                        "course_code": course_code,
                        "state": "never_taken",
                        "expires_on": None,
                    }
                )
            elif (
                record["expires_on"]
                and units.parse_date(record["expires_on"], "expires on") <= horizon
            ):
                expiry = units.parse_date(record["expires_on"], "expires on")
                due.append(
                    {
                        "employee_code": employee["code"],
                        "course_code": course_code,
                        "state": "expired" if expiry < day else "expiring",
                        "expires_on": record["expires_on"],
                    }
                )
    due.sort(key=lambda row: (row["expires_on"] or "0001-01-01", row["employee_code"]))
    return {
        "as_of": day.isoformat(),
        "horizon_days": horizon_days,
        "horizon_on": horizon.isoformat(),
        "due": due,
        "due_count": len(due),
    }
