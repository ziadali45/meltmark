"""Maintenance: preventive plans, work orders, relining, downtime.

A plan fires on whichever trigger comes first: calendar interval, heats
since the plan last ran, or refractory lining remaining at/below a
threshold. Starting a breakdown or reline work order takes the asset out
of service, which is what blocks heat creation, pouring and cycle
scheduling elsewhere; completing it returns the asset only when no other
open work still holds it."""

from datetime import timedelta
from typing import Any

from meltmark import assets, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, parse_moment, require_positive


def create_plan(
    store: Store,
    actor: str | None,
    code: str,
    asset_kind: str,
    asset_code: str,
    title: str,
    interval_days: int | None = None,
    interval_heats: int | None = None,
    lining_threshold: int | None = None,
    at: str | None = None,
) -> dict[str, Any]:
    """Create a preventive plan. At least one trigger is required; a plan
    that can never fire is a data-entry error, not a plan."""
    code = clean_code(code, "plan code")
    title = clean_text(title, "plan title")
    triggers = {
        "interval days": interval_days,
        "interval heats": interval_heats,
        "lining threshold": lining_threshold,
    }
    if all(value is None for value in triggers.values()):
        raise ValidationError("a plan needs a calendar, heats, or lining trigger")
    for name, value in triggers.items():
        if value is not None:
            require_positive(value, name)
    stamp = at or utc_now()
    start = parse_moment(stamp, "plan start")
    with store.mutation(actor) as who:
        asset = assets.get_asset(store, asset_kind, asset_code)
        if asset["status"] == "retired":
            raise ConflictError(f"{asset['asset_kind']} {asset['asset_code']} is retired")
        next_due = (start + timedelta(days=interval_days)).isoformat() if interval_days else None
        store.insert_unique(
            "INSERT INTO maintenance_plans (code, asset_kind, asset_code, title, "
            "interval_days, interval_heats, lining_threshold, baseline_heats, "
            "next_due_at, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                asset["asset_kind"],
                asset["asset_code"],
                title,
                interval_days,
                interval_heats,
                lining_threshold,
                asset["lining_heats"] or 0,
                next_due,
                stamp,
            ),
            "maintenance plan",
            code,
        )
        store.audit(who, "create", "maintenance_plan", code, title)
    return get_plan(store, code)


def get_plan(store: Store, code: str, as_of: str | None = None) -> dict[str, Any]:
    code = clean_code(code, "plan code")
    row = store.one_or_raise(
        "SELECT * FROM maintenance_plans WHERE code = ?", (code,), "maintenance plan", code
    )
    row["due_reasons"] = _due_reasons(store, row, as_of or utc_now())
    row["due"] = bool(row["due_reasons"]) and row["status"] == "active"
    return row


def list_plans(store: Store, as_of: str | None = None) -> list[dict[str, Any]]:
    stamp = as_of or utc_now()
    parse_moment(stamp, "as of")
    rows = store.rows("SELECT * FROM maintenance_plans ORDER BY code")
    for row in rows:
        row["due_reasons"] = _due_reasons(store, row, stamp)
        row["due"] = bool(row["due_reasons"]) and row["status"] == "active"
    return rows


def _due_reasons(store: Store, plan: dict[str, Any], as_of: str) -> list[str]:
    reasons: list[str] = []
    moment = parse_moment(as_of, "as of")
    if plan["next_due_at"] and parse_moment(plan["next_due_at"], "next due") <= moment:
        reasons.append("calendar")
    asset = assets.get_asset(store, plan["asset_kind"], plan["asset_code"])
    heats = asset["lining_heats"]
    if (
        plan["interval_heats"] is not None
        and heats is not None
        and heats - int(plan["baseline_heats"]) >= int(plan["interval_heats"])
    ):
        reasons.append("heats")
    remaining = asset["lining_remaining"]
    if (
        plan["lining_threshold"] is not None
        and remaining is not None
        and remaining <= int(plan["lining_threshold"])
    ):
        reasons.append("lining")
    return reasons


def retire_plan(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    with store.mutation(actor) as who:
        plan = get_plan(store, code)
        if plan["status"] == "retired":
            raise ConflictError(f"plan {plan['code']} is already retired")
        store.conn.execute(
            "UPDATE maintenance_plans SET status = 'retired' WHERE id = ?", (plan["id"],)
        )
        store.audit(who, "retire", "maintenance_plan", plan["code"])
    return get_plan(store, code)


def generate_due(store: Store, actor: str | None, as_of: str | None = None) -> dict[str, Any]:
    """Raise a work order for every due active plan that has none open.
    Running it twice creates nothing the second time."""
    stamp = as_of or utc_now()
    parse_moment(stamp, "as of")
    created: list[dict[str, Any]] = []
    with store.mutation(actor) as who:
        for plan in list_plans(store, stamp):
            if not plan["due"]:
                continue
            open_row = store.one(
                "SELECT COUNT(*) AS n FROM work_orders WHERE plan_id = ? "
                "AND status IN ('open', 'in_progress')",
                (plan["id"],),
            )
            assert open_row is not None
            if open_row["n"]:
                continue
            count = store.one(
                "SELECT COUNT(*) AS n FROM work_orders WHERE plan_id = ?", (plan["id"],)
            )
            assert count is not None
            code = f"{plan['code']}-WO-{int(count['n']) + 1}"
            kind = "reline" if "lining" in plan["due_reasons"] else "preventive"
            store.insert_unique(
                "INSERT INTO work_orders (code, plan_id, asset_kind, asset_code, kind, "
                "title, due_at, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    code,
                    plan["id"],
                    plan["asset_kind"],
                    plan["asset_code"],
                    kind,
                    plan["title"],
                    stamp,
                    utc_now(),
                ),
                "work order",
                code,
            )
            store.audit(
                who, "generate", "work_order", code, f"plan={plan['code']} {plan['due_reasons']}"
            )
            created.append(
                {
                    "code": code,
                    "plan_code": plan["code"],
                    "kind": kind,
                    "due_reasons": plan["due_reasons"],
                }
            )
    return {"as_of": stamp, "created": created}


def create_work_order(
    store: Store,
    actor: str | None,
    code: str,
    asset_kind: str,
    asset_code: str,
    kind: str,
    title: str,
    due_at: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Raise a work order. A breakdown takes the asset out of service at
    once — it is already down — while planned work blocks the asset only
    when it starts."""
    code = clean_code(code, "work order code")
    kind = specs.check_member(kind, specs.WORK_ORDER_KINDS, "work order kind")
    title = clean_text(title, "work order title")
    if due_at:
        parse_moment(due_at, "due at")
    with store.mutation(actor) as who:
        asset = assets.get_asset(store, asset_kind, asset_code)
        if asset["status"] == "retired":
            raise ConflictError(f"{asset['asset_kind']} {asset['asset_code']} is retired")
        store.insert_unique(
            "INSERT INTO work_orders (code, asset_kind, asset_code, kind, title, "
            "due_at, notes, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                asset["asset_kind"],
                asset["asset_code"],
                kind,
                title,
                due_at,
                notes.strip(),
                utc_now(),
            ),
            "work order",
            code,
        )
        if kind == "breakdown":
            assets.set_asset_status(store, asset["asset_kind"], int(asset["id"]), "maintenance")
        store.audit(who, "create", "work_order", code, f"{kind} {asset['asset_code']}")
    return get_work_order(store, code)


def get_work_order(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "work order code")
    row = store.one_or_raise(
        "SELECT w.*, p.code AS plan_code FROM work_orders w "
        "LEFT JOIN maintenance_plans p ON p.id = w.plan_id WHERE w.code = ?",
        (code,),
        "work order",
        code,
    )
    row["allowed_transitions"] = list(specs.WORK_ORDER_TRANSITIONS[row["status"]])
    return row


def list_work_orders(
    store: Store, status: str | None = None, asset_code: str | None = None
) -> list[dict[str, Any]]:
    s = specs.check_member(status, specs.WORK_ORDER_STATUSES, "status") if status else None
    code = clean_code(asset_code, "asset code") if asset_code else None
    return store.rows(
        "SELECT w.*, p.code AS plan_code FROM work_orders w "
        "LEFT JOIN maintenance_plans p ON p.id = w.plan_id "
        "WHERE (? IS NULL OR w.status = ?) AND (? IS NULL OR w.asset_code = ?) "
        "ORDER BY w.due_at IS NULL, w.due_at, w.code",
        (s, s, code, code),
    )


def overdue_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Open work past its due time, and recorded downtime by asset."""
    stamp = as_of or utc_now()
    moment = parse_moment(stamp, "as of")
    overdue = [
        row
        for row in list_work_orders(store)
        if row["status"] in ("open", "in_progress")
        and row["due_at"]
        and parse_moment(row["due_at"], "due at") < moment
    ]
    downtime = store.rows(
        "SELECT asset_kind, asset_code, COUNT(*) AS completed, "
        "COALESCE(SUM(downtime_minutes), 0) AS downtime_minutes "
        "FROM work_orders WHERE status = 'completed' "
        "GROUP BY asset_kind, asset_code ORDER BY asset_kind, asset_code"
    )
    return {"as_of": stamp, "overdue": overdue, "downtime_by_asset": downtime}


def _release_asset(store: Store, order: dict[str, Any]) -> None:
    """Return the asset to service unless other open work still holds it:
    an in-progress order, or an open breakdown (the asset is still down)."""
    held = store.one(
        "SELECT COUNT(*) AS n FROM work_orders WHERE asset_kind = ? AND asset_code = ? "
        "AND id != ? AND (status = 'in_progress' "
        "OR (status = 'open' AND kind = 'breakdown'))",
        (order["asset_kind"], order["asset_code"], order["id"]),
    )
    assert held is not None
    if held["n"]:
        return
    asset = assets.get_asset(store, order["asset_kind"], order["asset_code"])
    if asset["status"] in ("maintenance", "relining"):
        assets.set_asset_status(store, order["asset_kind"], int(asset["id"]), "available")


def start_work_order(
    store: Store, actor: str | None, code: str, at: str | None = None
) -> dict[str, Any]:
    """Start planned work: the asset leaves service now. A reline puts a
    furnace or ladle into relining; everything else is maintenance."""
    stamp = at or utc_now()
    parse_moment(stamp, "started at")
    with store.mutation(actor) as who:
        order = get_work_order(store, code)
        specs.check_transition(
            "work order",
            order["code"],
            order["status"],
            "in_progress",
            specs.WORK_ORDER_TRANSITIONS,
        )
        asset = assets.get_asset(store, order["asset_kind"], order["asset_code"])
        if asset["status"] == "in_use":
            raise ConflictError(f"ladle {asset['asset_code']} is in use; finish the pour first")
        held_status = (
            "relining"
            if order["kind"] == "reline" and order["asset_kind"] != "treatment_unit"
            else "maintenance"
        )
        store.conn.execute(
            "UPDATE work_orders SET status = 'in_progress', started_at = ? WHERE id = ?",
            (stamp, order["id"]),
        )
        assets.set_asset_status(store, order["asset_kind"], int(asset["id"]), held_status)
        store.audit(who, "start", "work_order", order["code"], held_status)
    return get_work_order(store, code)


def complete_work_order(
    store: Store,
    actor: str | None,
    code: str,
    downtime_minutes: int | None = None,
    at: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Complete work in progress. Downtime defaults to elapsed time since
    start. A reline records the old lining's heats and resets the counter;
    a plan order advances the plan's baseline and next calendar due."""
    if downtime_minutes is not None and downtime_minutes < 0:
        raise ValidationError("downtime must not be negative")
    stamp = at or utc_now()
    finished = parse_moment(stamp, "completed at")
    with store.mutation(actor) as who:
        order = get_work_order(store, code)
        specs.check_transition(
            "work order",
            order["code"],
            order["status"],
            "completed",
            specs.WORK_ORDER_TRANSITIONS,
        )
        if order["started_at"] and finished < parse_moment(order["started_at"], "started at"):
            raise ValidationError("completion is before the work started")
        if downtime_minutes is None:
            started = parse_moment(order["started_at"], "started at")
            downtime_minutes = int((finished - started).total_seconds()) // 60
        asset = assets.get_asset(store, order["asset_kind"], order["asset_code"])
        if order["kind"] == "reline":
            if asset["lining_heats"] is None:
                raise ConflictError(
                    f"{order['asset_kind']} {order['asset_code']} has no lining to reline"
                )
            store.conn.execute(
                "INSERT INTO relining_records (work_order_id, asset_kind, asset_code, "
                "previous_heats, lining_limit, completed_at, actor) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    order["id"],
                    order["asset_kind"],
                    order["asset_code"],
                    asset["lining_heats"],
                    asset["lining_limit"],
                    stamp,
                    who,
                ),
            )
            assets.reset_lining(store, order["asset_kind"], int(asset["id"]))
        store.conn.execute(
            "UPDATE work_orders SET status = 'completed', completed_at = ?, "
            "downtime_minutes = ?, notes = CASE WHEN ? != '' THEN ? ELSE notes END "
            "WHERE id = ?",
            (stamp, downtime_minutes, notes.strip(), notes.strip(), order["id"]),
        )
        if order["plan_id"] is not None:
            plan = store.one_or_raise(
                "SELECT * FROM maintenance_plans WHERE id = ?",
                (order["plan_id"],),
                "maintenance plan",
                str(order["plan_id"]),
            )
            fresh = assets.get_asset(store, order["asset_kind"], order["asset_code"])
            next_due = (
                (finished + timedelta(days=int(plan["interval_days"]))).isoformat()
                if plan["interval_days"]
                else None
            )
            store.conn.execute(
                "UPDATE maintenance_plans SET last_done_at = ?, baseline_heats = ?, "
                "next_due_at = ? WHERE id = ?",
                (stamp, fresh["lining_heats"] or 0, next_due, plan["id"]),
            )
        _release_asset(store, order)
        store.audit(who, "complete", "work_order", order["code"], f"downtime={downtime_minutes}m")
    return get_work_order(store, code)


def cancel_work_order(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    with store.mutation(actor) as who:
        order = get_work_order(store, code)
        specs.check_transition(
            "work order",
            order["code"],
            order["status"],
            "cancelled",
            specs.WORK_ORDER_TRANSITIONS,
        )
        store.conn.execute(
            "UPDATE work_orders SET status = 'cancelled' WHERE id = ?", (order["id"],)
        )
        _release_asset(store, order)
        store.audit(who, "cancel", "work_order", order["code"])
    return get_work_order(store, code)


def list_relinings(store: Store, asset_code: str | None = None) -> list[dict[str, Any]]:
    code = clean_code(asset_code, "asset code") if asset_code else None
    return store.rows(
        "SELECT r.*, w.code AS work_order_code FROM relining_records r "
        "JOIN work_orders w ON w.id = r.work_order_id "
        "WHERE (? IS NULL OR r.asset_code = ?) ORDER BY r.completed_at, r.id",
        (code, code),
    )
