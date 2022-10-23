"""Crew and shifts: employees, certified skills, shift rosters, and
labour bookings against heats, orders, work orders and route steps.

Rates are integer cents per minute. Overtime past 480 booked minutes in
a day pays time-and-a-half; cost is exact milli-cents so the half cent
is never rounded away. Skill sign-off is attribution: the named
employee is recorded, the actor who entered it stays in the audit."""

from datetime import date
from typing import Any

from meltmark import heats, lots, maintenance, orders, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, code_filter, parse_date, require_non_negative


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


def create_shift(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    start_minute: int,
    end_minute: int,
) -> dict[str, Any]:
    """A shift window in minutes from midnight; an end at or before the
    start wraps past midnight (night shift), duration stays positive."""
    code = clean_code(code, "shift code")
    name = clean_text(name, "shift name")
    for label, minute in (("start", start_minute), ("end", end_minute)):
        if not (0 <= minute < 1_440):
            raise ValidationError(f"shift {label} minute must be 0..1439, got {minute}")
    if start_minute == end_minute:
        raise ValidationError("a shift cannot start and end at the same minute")
    with store.audited(actor, "create", "shift", code) as entry:
        entry.detail = f"{start_minute}-{end_minute}"
        store.insert_unique(
            "INSERT INTO shifts (code, name, start_minute, end_minute, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (code, name, start_minute, end_minute, utc_now()),
            "shift",
            code,
        )
    return get_shift(store, code)


def shift_duration_minutes(shift: dict[str, Any]) -> int:
    start, end = int(shift["start_minute"]), int(shift["end_minute"])
    return end - start if end > start else end + 1_440 - start


def get_shift(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "shift code")
    row = store.one_or_raise("SELECT * FROM shifts WHERE code = ?", (code,), "shift", code)
    row["duration_minutes"] = shift_duration_minutes(row)
    row["wraps_midnight"] = int(row["end_minute"]) <= int(row["start_minute"])
    return row


def list_shifts(store: Store) -> list[dict[str, Any]]:
    rows = store.rows("SELECT * FROM shifts ORDER BY start_minute, code")
    for row in rows:
        row["duration_minutes"] = shift_duration_minutes(row)
    return rows


def _windows_overlap(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Overlap on a 24h clock, treating wrapped windows as two pieces."""

    def pieces(shift: dict[str, Any]) -> list[tuple[int, int]]:
        start, end = int(shift["start_minute"]), int(shift["end_minute"])
        return [(start, end)] if end > start else [(start, 1_440), (0, end)]

    return any(
        a_start < b_end and b_start < a_end
        for a_start, a_end in pieces(a)
        for b_start, b_end in pieces(b)
    )


def roster_employee(
    store: Store,
    actor: str | None,
    code: str,
    employee_code: str,
    shift_code: str,
    work_date: str,
) -> dict[str, Any]:
    """Put an employee on a shift for one date. Overlapping shifts on the
    same date conflict; split shifts that do not overlap are allowed."""
    code = clean_code(code, "roster code")
    day = parse_date(work_date, "work date").isoformat()
    with store.audited(actor, "roster", "employee", employee_code) as entry:
        employee = get_employee(store, employee_code)
        if employee["status"] != "active":
            raise ConflictError(f"employee {employee['code']} is {employee['status']}")
        shift = get_shift(store, shift_code)
        existing = store.rows(
            "SELECT s.* FROM shift_rosters r JOIN shifts s ON s.id = r.shift_id "
            "WHERE r.employee_id = ? AND r.work_date = ?",
            (employee["id"], day),
        )
        for other in existing:
            if _windows_overlap(shift, other):
                raise ConflictError(
                    f"employee {employee['code']} already works shift "
                    f"{other['code']} on {day}, overlapping {shift['code']}"
                )
        entry.code = employee["code"]
        entry.detail = f"{code} shift={shift['code']} date={day}"
        store.insert_unique(
            "INSERT INTO shift_rosters (code, employee_id, shift_id, work_date) "
            "VALUES (?, ?, ?, ?)",
            (code, employee["id"], shift["id"], day),
            "roster entry",
            code,
        )
    return {
        "code": code,
        "employee_code": employee["code"],
        "shift_code": shift["code"],
        "work_date": day,
        "duration_minutes": shift["duration_minutes"],
    }


def list_roster(
    store: Store, work_date: str | None = None, employee_code: str | None = None
) -> list[dict[str, Any]]:
    day = parse_date(work_date, "work date").isoformat() if work_date else None
    return store.filtered(
        "SELECT r.code, r.work_date, e.code AS employee_code, e.name AS employee_name, "
        "s.code AS shift_code, s.start_minute, s.end_minute FROM shift_rosters r "
        "JOIN employees e ON e.id = r.employee_id JOIN shifts s ON s.id = r.shift_id",
        [
            ("r.work_date = ?", day),
            code_filter("e.code = ?", employee_code, "employee code"),
        ],
        "r.work_date, s.start_minute, e.code",
    )


def _resolve_target(
    store: Store, target_kind: str, target_code: str, step: str
) -> dict[str, int | None]:
    """Resolve a booking target to its foreign keys, validating that the
    named heat/order/work order/lot (and route step) really exists."""
    keys: dict[str, int | None] = {
        "heat_id": None,
        "order_id": None,
        "work_order_id": None,
        "lot_id": None,
    }
    if target_kind == "heat":
        keys["heat_id"] = int(heats.get_heat(store, target_code)["id"])
    elif target_kind == "order":
        keys["order_id"] = int(orders.get_order(store, target_code)["id"])
    elif target_kind == "work_order":
        keys["work_order_id"] = int(maintenance.get_work_order(store, target_code)["id"])
    else:
        if step not in specs.ROUTE_STEPS:
            raise ValidationError(
                f"route step must be one of {', '.join(specs.ROUTE_STEPS)}; got {step!r}"
            )
        lot = lots.get_lot(store, target_code)
        keys["lot_id"] = int(lot["id"])
        keys["order_id"] = int(lot["order_id"])
    return keys


def book_labour(
    store: Store,
    actor: str | None,
    code: str,
    employee_code: str,
    target_kind: str,
    target_code: str,
    minutes: int,
    work_date: str,
    step: str = "",
) -> dict[str, Any]:
    """Book minutes against a heat, order, work order or route step.
    Minutes past 480 already booked that day are overtime at
    time-and-a-half; the rate is snapshotted from the employee."""
    code = clean_code(code, "labour booking code")
    target_kind = specs.check_member(target_kind, specs.LABOUR_TARGETS, "labour target")
    if not (0 < minutes <= specs.MAX_BOOKING_MINUTES):
        raise ValidationError(
            f"booked minutes must be 1..{specs.MAX_BOOKING_MINUTES}, got {minutes}"
        )
    day = parse_date(work_date, "work date").isoformat()
    if target_kind != "route_step" and step:
        raise ValidationError("a route step only applies to route_step bookings")
    with store.audited(actor, "book_labour", "employee", employee_code) as entry:
        employee = get_employee(store, employee_code)
        if employee["status"] != "active":
            raise ConflictError(f"employee {employee['code']} is {employee['status']}")
        keys = _resolve_target(store, target_kind, target_code, step)
        already = store.aggregate(
            "SELECT COALESCE(SUM(minutes), 0) AS m FROM labour_bookings "
            "WHERE employee_id = ? AND work_date = ?",
            (employee["id"], day),
        )
        regular = max(0, min(minutes, specs.OVERTIME_THRESHOLD_MINUTES - int(already["m"])))
        overtime = minutes - regular
        rate = int(employee["rate_cents_per_minute"])
        cost_mc = (2 * regular + 3 * overtime) * rate * 500
        entry.code = employee["code"]
        entry.detail = f"{code} {target_kind}={target_code} {minutes}min ot={overtime}"
        store.insert_unique(
            "INSERT INTO labour_bookings (code, employee_id, target_kind, heat_id, "
            "order_id, work_order_id, lot_id, step, work_date, minutes, "
            "regular_minutes, overtime_minutes, rate_cents_per_minute, "
            "cost_milli_cents, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                employee["id"],
                target_kind,
                keys["heat_id"],
                keys["order_id"],
                keys["work_order_id"],
                keys["lot_id"],
                step,
                day,
                minutes,
                regular,
                overtime,
                rate,
                cost_mc,
                entry.actor,
                utc_now(),
            ),
            "labour booking",
            code,
        )
    return get_booking(store, code)


def get_booking(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "labour booking code")
    row = store.one_or_raise(
        "SELECT b.*, e.code AS employee_code, h.code AS heat_code, "
        "o.code AS order_code, w.code AS work_order_code, l.code AS lot_code "
        "FROM labour_bookings b JOIN employees e ON e.id = b.employee_id "
        "LEFT JOIN heats h ON h.id = b.heat_id LEFT JOIN orders o ON o.id = b.order_id "
        "LEFT JOIN work_orders w ON w.id = b.work_order_id "
        "LEFT JOIN lots l ON l.id = b.lot_id WHERE b.code = ?",
        (code,),
        "labour booking",
        code,
    )
    row["cost_cents"] = int(row["cost_milli_cents"]) // 1000
    row["cost_remainder_milli_cents"] = int(row["cost_milli_cents"]) % 1000
    return row


def list_bookings(
    store: Store,
    employee_code: str | None = None,
    target_kind: str | None = None,
    work_date: str | None = None,
) -> list[dict[str, Any]]:
    day = parse_date(work_date, "work date").isoformat() if work_date else None
    return store.filtered(
        "SELECT b.code, b.target_kind, b.step, b.work_date, b.minutes, "
        "b.overtime_minutes, b.cost_milli_cents, e.code AS employee_code "
        "FROM labour_bookings b JOIN employees e ON e.id = b.employee_id",
        [
            code_filter("e.code = ?", employee_code, "employee code"),
            specs.member_filter(
                "b.target_kind = ?", target_kind, specs.LABOUR_TARGETS, "labour target"
            ),
            ("b.work_date = ?", day),
        ],
        "b.work_date, b.code",
    )


def labour_cost_for_order(store: Store, order_code: str) -> dict[str, Any]:
    """Labour booked directly to an order plus route-step bookings on its
    lots (route bookings carry the lot's order). Heat and work-order
    labour is reported separately, not silently allocated."""
    order = orders.get_order(store, order_code)
    rows = store.rows(
        "SELECT target_kind, COUNT(*) AS bookings, SUM(minutes) AS minutes, "
        "SUM(overtime_minutes) AS overtime_minutes, "
        "SUM(cost_milli_cents) AS cost_milli_cents FROM labour_bookings "
        "WHERE order_id = ? GROUP BY target_kind ORDER BY target_kind",
        (order["id"],),
    )
    total_mc = sum(int(r["cost_milli_cents"]) for r in rows)
    return {
        "order_code": order["code"],
        "by_target": rows,
        "minutes": sum(int(r["minutes"]) for r in rows),
        "overtime_minutes": sum(int(r["overtime_minutes"]) for r in rows),
        "cost_milli_cents": total_mc,
        "cost_cents": total_mc // 1000,
        "cost_remainder_milli_cents": total_mc % 1000,
        "cost_per_unit_milli_cents": total_mc // int(order["quantity"]),
    }


def labour_report(
    store: Store, start_date: str | None = None, end_date: str | None = None
) -> dict[str, Any]:
    """Booked labour by employee and by target kind over a date range."""
    start = parse_date(start_date, "start date").isoformat() if start_date else None
    end = parse_date(end_date, "end date").isoformat() if end_date else None
    if start and end and end < start:
        raise ValidationError("end date is before start date")
    by_employee = store.filtered(
        "SELECT e.code AS employee_code, e.role, COUNT(*) AS bookings, "
        "SUM(b.minutes) AS minutes, SUM(b.overtime_minutes) AS overtime_minutes, "
        "SUM(b.cost_milli_cents) AS cost_milli_cents FROM labour_bookings b "
        "JOIN employees e ON e.id = b.employee_id",
        [("b.work_date >= ?", start), ("b.work_date <= ?", end)],
        "e.code",
        group_by="e.id",
    )
    by_target = store.filtered(
        "SELECT b.target_kind, COUNT(*) AS bookings, SUM(b.minutes) AS minutes, "
        "SUM(b.cost_milli_cents) AS cost_milli_cents FROM labour_bookings b",
        [("b.work_date >= ?", start), ("b.work_date <= ?", end)],
        "b.target_kind",
        group_by="b.target_kind",
    )
    total_mc = sum(int(r["cost_milli_cents"]) for r in by_employee)
    return {
        "start_date": start,
        "end_date": end,
        "by_employee": by_employee,
        "by_target": by_target,
        "total_minutes": sum(int(r["minutes"]) for r in by_employee),
        "total_overtime_minutes": sum(int(r["overtime_minutes"]) for r in by_employee),
        "total_cost_milli_cents": total_mc,
        "total_cost_cents": total_mc // 1000,
    }
