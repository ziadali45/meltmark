"""Crew and shifts: employees, certified skills, shift rosters, and
labour bookings against heats, orders, work orders and route steps.

Rates are integer cents per minute. Overtime past 480 booked minutes in
a day pays time-and-a-half; cost is exact milli-cents so the half cent
is never rounded away. Skill sign-off is attribution: the named
employee is recorded, the actor who entered it stays in the audit."""

from datetime import date
from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, parse_date, require_non_negative


def create_employee(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    role: str,
    rate_cents_per_minute: int,
    hired_on: str | None = None,
) -> dict[str, Any]:
    code = clean_code(code, "employee code")
    name = clean_text(name, "employee name")
    role = specs.check_member(role, specs.EMPLOYEE_ROLES, "role")
    require_non_negative(rate_cents_per_minute, "rate per minute")
    hired = parse_date(hired_on, "hired on").isoformat() if hired_on else None
    with store.audited(actor, "create", "employee", code) as entry:
        entry.detail = f"role={role} rate={rate_cents_per_minute}c/min"
        store.insert_unique(
            "INSERT INTO employees (code, name, role, rate_cents_per_minute, hired_on, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (code, name, role, rate_cents_per_minute, hired, utc_now()),
            "employee",
            code,
        )
    return get_employee(store, code)


def get_employee(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "employee code")
    row = store.one_or_raise("SELECT * FROM employees WHERE code = ?", (code,), "employee", code)
    row["skills"] = store.rows(
        "SELECT skill, level, certified_until FROM employee_skills "
        "WHERE employee_id = ? ORDER BY skill",
        (row["id"],),
    )
    return row


def list_employees(
    store: Store, role: str | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    return store.filtered(
        "SELECT e.*, COUNT(s.skill) AS skills FROM employees e "
        "LEFT JOIN employee_skills s ON s.employee_id = e.id",
        [
            specs.member_filter("e.role = ?", role, specs.EMPLOYEE_ROLES, "role"),
            specs.member_filter("e.status = ?", status, specs.EMPLOYEE_STATUSES, "status"),
        ],
        "e.code",
        group_by="e.id",
    )


def set_employee_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    status = specs.check_member(status, specs.EMPLOYEE_STATUSES, "status")
    with store.audited(actor, "set_status", "employee", code) as entry:
        employee = get_employee(store, code)
        if employee["status"] == status:
            raise ConflictError(f"employee {employee['code']} is already {status}")
        store.conn.execute("UPDATE employees SET status = ? WHERE id = ?", (status, employee["id"]))
        entry.code, entry.detail = employee["code"], f"status={status}"
    return get_employee(store, code)


def certify_skill(
    store: Store,
    actor: str | None,
    employee_code: str,
    skill: str,
    level: int = 1,
    certified_until: str | None = None,
) -> dict[str, Any]:
    """Grant or renew one certified skill (level 1..3, optional expiry)."""
    skill = specs.check_member(skill, specs.SKILLS, "skill")
    if not (1 <= level <= 3):
        raise ValidationError(f"skill level must be 1..3, got {level}")
    until = parse_date(certified_until, "certified until").isoformat() if certified_until else None
    with store.audited(actor, "certify", "employee", employee_code) as entry:
        employee = get_employee(store, employee_code)
        entry.code = employee["code"]
        entry.detail = f"{skill} level={level} until={until or 'open'}"
        store.conn.execute(
            "INSERT INTO employee_skills (employee_id, skill, level, certified_until) "
            "VALUES (?, ?, ?, ?) ON CONFLICT(employee_id, skill) DO UPDATE SET "
            "level = excluded.level, certified_until = excluded.certified_until",
            (employee["id"], skill, level, until),
        )
    return get_employee(store, employee_code)


def require_skill(
    store: Store,
    employee_code: str,
    skill: str,
    min_level: int = 2,
    on: date | None = None,
) -> dict[str, Any]:
    """The sign-off gate: an active employee holding the skill at the
    required level, unexpired on the day. Returns the employee row so
    callers can record who signed."""
    skill = specs.check_member(skill, specs.SKILLS, "skill")
    employee = get_employee(store, employee_code)
    if employee["status"] != "active":
        raise ConflictError(f"employee {employee['code']} is {employee['status']}")
    held = next((s for s in employee["skills"] if s["skill"] == skill), None)
    if held is None:
        raise ConflictError(f"employee {employee['code']} has no {skill} certification")
    if int(held["level"]) < min_level:
        raise ConflictError(
            f"employee {employee['code']} {skill} level {held['level']} "
            f"is below the required {min_level}"
        )
    day = on or date.today()
    if held["certified_until"] and parse_date(held["certified_until"], "certified until") < day:
        raise ConflictError(
            f"employee {employee['code']} {skill} certification expired {held['certified_until']}"
        )
    return employee
