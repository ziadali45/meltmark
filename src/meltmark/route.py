"""Finishing route execution for casting lots.

Steps run strictly in sequence. Rework sends a lot back to an earlier
completed step with a reason code: the superseded attempt rows are kept
(marked reworked) and a fresh attempt is created, so the history of what
was done, by whom, and why it was redone is never overwritten."""

from typing import Any

from meltmark import lots, scrap_costs, specs, training
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import parse_moment, require_non_negative, require_positive


def _current_rows(store: Store, lot_id: int) -> list[dict[str, Any]]:
    """Latest attempt row per step, in route sequence."""
    return store.rows(
        "SELECT rs.* FROM route_steps rs WHERE rs.lot_id = ? AND rs.attempt = "
        "(SELECT MAX(attempt) FROM route_steps WHERE lot_id = rs.lot_id AND step = rs.step) "
        "ORDER BY rs.sequence",
        (lot_id,),
    )


def _require_in_route(lot: dict[str, Any]) -> None:
    if lot["status"] != "in_route":
        raise ConflictError(f"lot {lot['code']} is {lot['status']}; route is closed")


def start_step(
    store: Store, actor: str | None, lot_code: str, step: str, at: str | None = None
) -> dict[str, Any]:
    """Start the lot's current step. Out-of-sequence starts are refused."""
    step = specs.check_member(step, specs.ROUTE_STEPS, "route step")
    with store.audited(actor, "start_step", "lot", lot_code) as entry:
        entry.detail = step
        lot = lots.get_lot(store, lot_code)
        _require_in_route(lot)
        rows = _current_rows(store, lot["id"])
        current = next((r for r in rows if r["status"] in ("pending", "in_progress")), None)
        if current is None:
            raise ConflictError(f"lot {lot['code']} has no remaining route steps")
        if current["step"] != step:
            raise ConflictError(f"lot {lot['code']} current step is {current['step']}, not {step}")
        if current["status"] == "in_progress":
            raise ConflictError(f"step {step} on lot {lot['code']} is already in progress")
        store.conn.execute(
            "UPDATE route_steps SET status = 'in_progress', operator = ?, started_at = ? "
            "WHERE id = ?",
            (entry.actor, at or utc_now(), current["id"]),
        )
        entry.code = lot["code"]
    return lots.get_lot(store, lot_code)


def complete_step(
    store: Store,
    actor: str | None,
    lot_code: str,
    step: str,
    at: str | None = None,
    duration_minutes: int | None = None,
    employee_code: str | None = None,
) -> dict[str, Any]:
    """Complete an in-progress step, recording operator and duration.
    Duration is derived from the timestamps unless given explicitly;
    completing the final step completes the lot. A named employee
    must hold current competency for the step where required."""
    step = specs.check_member(step, specs.ROUTE_STEPS, "route step")
    if duration_minutes is not None:
        require_non_negative(duration_minutes, "duration")
    with store.audited(actor, "complete_step", "lot", lot_code) as entry:
        if employee_code:
            training.require_competency(store, employee_code, step)
        lot = lots.get_lot(store, lot_code)
        _require_in_route(lot)
        rows = _current_rows(store, lot["id"])
        row = next((r for r in rows if r["step"] == step), None)
        if row is None:
            raise ConflictError(f"lot {lot['code']} has no route step {step}")
        if row["status"] != "in_progress":
            raise ConflictError(f"step {step} on lot {lot['code']} is {row['status']}")
        stamp = at or utc_now()
        if duration_minutes is None:
            elapsed = parse_moment(stamp, "completion time") - parse_moment(
                row["started_at"], "start"
            )
            if elapsed.total_seconds() < 0:
                raise ValidationError("step completion is before it started")
            duration_minutes = int(elapsed.total_seconds()) // 60
        store.conn.execute(
            "UPDATE route_steps SET status = 'completed', operator = ?, completed_at = ?, "
            "duration_minutes = ? WHERE id = ?",
            (entry.actor, stamp, duration_minutes, row["id"]),
        )
        remaining = [r for r in rows if r["step"] != step and r["status"] != "completed"]
        if not remaining:
            store.conn.execute("UPDATE lots SET status = 'completed' WHERE id = ?", (lot["id"],))
        entry.code, entry.detail = lot["code"], f"{step} {duration_minutes}min"
    return lots.get_lot(store, lot_code)


def rework_lot(
    store: Store, actor: str | None, lot_code: str, step: str, reason_code: str
) -> dict[str, Any]:
    """Send a lot back to an earlier completed step. That step and every
    later step get a fresh attempt; the old rows stay as reworked history."""
    step = specs.check_member(step, specs.ROUTE_STEPS, "route step")
    reason = specs.check_member(reason_code, specs.REASON_CODES, "reason code")
    if step == "shakeout":
        raise ValidationError("a lot cannot be reworked back to shakeout")
    with store.audited(actor, "rework", "lot", lot_code) as entry:
        lot = lots.get_lot(store, lot_code)
        if lot["status"] == "scrapped":
            raise ConflictError(f"lot {lot['code']} is scrapped; nothing to rework")
        rows = _current_rows(store, lot["id"])
        target = next((r for r in rows if r["step"] == step), None)
        if target is None:
            raise ConflictError(f"lot {lot['code']} has no {step} route step recorded")
        if target["status"] != "completed":
            raise ConflictError(
                f"step {step} on lot {lot['code']} is {target['status']}; "
                "rework returns to a completed step"
            )
        if any(r["status"] == "in_progress" for r in rows):
            raise ConflictError(f"lot {lot['code']} has a step in progress; finish it first")
        for row in rows:
            if row["sequence"] < target["sequence"]:
                continue
            store.conn.execute(
                "UPDATE route_steps SET status = 'reworked', reason_code = ? WHERE id = ?",
                (reason, row["id"]),
            )
            store.conn.execute(
                "INSERT INTO route_steps (lot_id, step, sequence, attempt, status) "
                "VALUES (?, ?, ?, ?, 'pending')",
                (lot["id"], row["step"], row["sequence"], row["attempt"] + 1),
            )
        store.conn.execute("UPDATE lots SET status = 'in_route' WHERE id = ?", (lot["id"],))
        entry.code, entry.detail = lot["code"], f"back to {step}: {reason}"
    return lots.get_lot(store, lot_code)


def scrap_from_lot(
    store: Store, actor: str | None, lot_code: str, quantity: int, reason_code: str
) -> dict[str, Any]:
    """Scrap castings from a lot during finishing. Good quantity falls and
    scrap rises by the same count; scrapping the last good casting scraps
    the lot."""
    require_positive(quantity, "scrap quantity")
    reason = specs.check_member(reason_code, specs.REASON_CODES, "reason code")
    with store.audited(actor, "scrap", "lot", lot_code) as entry:
        lot = lots.get_lot(store, lot_code)
        _require_in_route(lot)
        if quantity > lot["quantity_good"]:
            raise ConflictError(
                f"lot {lot['code']} has {lot['quantity_good']} good castings, "
                f"cannot scrap {quantity}"
            )
        good = lot["quantity_good"] - quantity
        store.conn.execute(
            "UPDATE lots SET quantity_good = ?, quantity_scrap = quantity_scrap + ?, "
            "scrap_reason = ?, status = ? WHERE id = ?",
            (good, quantity, reason, "in_route" if good else "scrapped", lot["id"]),
        )
        current = next(
            (row for row in _current_rows(store, lot["id"]) if row["status"] != "completed"),
            None,
        )
        scrap_costs.record_scrap_event(
            store, lot["id"], quantity, reason, current["step"] if current else "", entry.actor
        )
        entry.code, entry.detail = lot["code"], f"{quantity} x {reason}"
    return lots.get_lot(store, lot_code)
