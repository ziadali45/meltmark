"""Inspection plans: what must be checked on a part in an alloy, and the
limits each check is judged against. Dimensional limits are integer
micrometres and hardness limits integer Brinell HB, so verdicts are exact;
NDT and visual checks carry no numeric limits and are judged pass/fail."""

from typing import Any

from meltmark import alloys, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, require_positive

_PLAN_SQL = """
SELECT p.*, a.code AS alloy_code
FROM inspection_plans p JOIN alloys a ON a.id = p.alloy_id
"""


def create_plan(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    alloy_code: str,
    revision: int = 1,
    sample_size: int = 1,
) -> dict[str, Any]:
    code = clean_code(code, "plan code")
    part_number = clean_text(part_number, "part number")
    require_positive(revision, "revision")
    require_positive(sample_size, "sample size")
    with store.mutation(actor) as who:
        alloy = alloys.get_alloy(store, alloy_code)
        if alloy["status"] != "active":
            raise ConflictError(f"alloy {alloy['code']} is retired; plans need an active alloy")
        store.insert_unique(
            "INSERT INTO inspection_plans "
            "(code, part_number, alloy_id, revision, sample_size, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (code, part_number, alloy["id"], revision, sample_size, utc_now()),
            "inspection plan",
            code,
        )
        store.audit(who, "create", "inspection_plan", code, f"{part_number} rev {revision}")
    return get_plan(store, code)


def get_plan(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "plan code")
    plan = store.one_or_raise(_PLAN_SQL + " WHERE p.code = ?", (code,), "inspection plan", code)
    plan["checks"] = store.rows(
        "SELECT * FROM plan_checks WHERE plan_id = ? ORDER BY id", (plan["id"],)
    )
    return plan


def list_plans(
    store: Store, status: str | None = None, part_number: str | None = None
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if status is not None:
        clauses.append("p.status = ?")
        params.append(specs.check_member(status, specs.PLAN_STATUSES, "plan status"))
    if part_number is not None:
        clauses.append("p.part_number = ?")
        params.append(clean_text(part_number, "part number"))
    where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = store.rows(_PLAN_SQL + where + " ORDER BY p.code", params)
    counts = {
        row["plan_id"]: row["n"]
        for row in store.rows("SELECT plan_id, COUNT(*) AS n FROM plan_checks GROUP BY plan_id")
    }
    for row in rows:
        row["check_count"] = counts.get(row["id"], 0)
    return rows


def set_plan_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    status = specs.check_member(status, specs.PLAN_STATUSES, "plan status")
    with store.mutation(actor) as who:
        plan = get_plan(store, code)
        if plan["status"] == status:
            raise ConflictError(f"plan {plan['code']} is already {status}")
        store.conn.execute(
            "UPDATE inspection_plans SET status = ? WHERE id = ?", (status, plan["id"])
        )
        store.audit(who, "set_status", "inspection_plan", plan["code"], status)
    return get_plan(store, code)


def add_check(
    store: Store,
    actor: str | None,
    plan_code: str,
    name: str,
    kind: str,
    min_value: int | None = None,
    max_value: int | None = None,
    nominal_value: int | None = None,
) -> dict[str, Any]:
    """Add one check to an active plan. Numeric kinds need both limits with
    min <= nominal <= max when a nominal is given; pass/fail kinds must not
    carry limits that would never be judged."""
    name = clean_text(name, "check name")
    kind = specs.check_member(kind, specs.CHECK_KINDS, "check kind")
    if kind in specs.NUMERIC_CHECK_KINDS:
        if min_value is None or max_value is None:
            raise ValidationError(f"{kind} check {name} needs both min and max limits")
        if min_value > max_value:
            raise ValidationError(f"check {name} min {min_value} exceeds max {max_value}")
        if nominal_value is not None and not min_value <= nominal_value <= max_value:
            raise ValidationError(f"check {name} nominal {nominal_value} outside its limits")
        if kind == "hardness" and not (min_value > 0 and max_value <= 1000):
            raise ValidationError("hardness limits must be within 1..1000 HB")
    elif min_value is not None or max_value is not None or nominal_value is not None:
        raise ValidationError(f"{kind} check {name} is pass/fail and takes no numeric limits")
    with store.mutation(actor) as who:
        plan = get_plan(store, plan_code)
        if plan["status"] != "active":
            raise ConflictError(f"plan {plan['code']} is retired; checks are frozen")
        store.insert_unique(
            "INSERT INTO plan_checks "
            "(plan_id, name, kind, min_value, max_value, nominal_value) VALUES (?, ?, ?, ?, ?, ?)",
            (plan["id"], name, kind, min_value, max_value, nominal_value),
            "plan check",
            name,
        )
        store.audit(who, "add_check", "inspection_plan", plan["code"], f"{name} ({kind})")
    return get_plan(store, plan_code)
