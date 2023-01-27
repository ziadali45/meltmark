"""Casting lots: the castings shaken out of one mold, and their route.

Every cavity is accounted for at shakeout: good plus scrap equals the
mold's cavity count, and scrap needs a reason code. The lot then follows
the finishing route in specs.ROUTE_STEPS; route.py drives the steps."""

from typing import Any

from meltmark import molds, scrap_costs, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, code_filter, require_non_negative

_SELECT = (
    "SELECT l.*, m.code AS mold_code, o.code AS order_code, o.part_number, "
    "a.code AS alloy_code, h.code AS heat_code FROM lots l "
    "JOIN molds m ON m.id = l.mold_id JOIN orders o ON o.id = l.order_id "
    "JOIN alloys a ON a.id = o.alloy_id LEFT JOIN heats h ON h.id = l.heat_id "
)


def _with_lot_scrap_share(row: dict[str, Any]) -> dict[str, Any]:
    total = row["quantity_good"] + row["quantity_scrap"]
    row["quantity_total"] = total
    row["scrap_bp"] = row["quantity_scrap"] * 10_000 // total if total else 0
    return row


def _create_route_steps(store: Store, lot_id: int, who: str, stamp: str) -> None:
    """Create the finishing route for a new lot, shakeout already done."""
    for sequence, step in enumerate(specs.ROUTE_STEPS, start=1):
        done = step == "shakeout"
        store.conn.execute(
            "INSERT INTO route_steps (lot_id, step, sequence, status, operator, "
            "started_at, completed_at, duration_minutes) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                lot_id,
                step,
                sequence,
                "completed" if done else "pending",
                who if done else None,
                stamp if done else None,
                stamp if done else None,
                0 if done else None,
            ),
        )


def shakeout_lot(
    store: Store,
    actor: str | None,
    code: str,
    mold_code: str,
    quantity_good: int,
    quantity_scrap: int = 0,
    scrap_reason: str | None = None,
    at: str | None = None,
) -> dict[str, Any]:
    """Shake out a poured mold into a lot. The mold moves poured -> shakeout
    -> closed, the shakeout route step is recorded complete by the actor,
    and the remaining route steps are created pending in order."""
    code = clean_code(code, "lot code")
    require_non_negative(quantity_good, "good quantity")
    require_non_negative(quantity_scrap, "scrap quantity")
    reason = (
        specs.check_member(scrap_reason, specs.REASON_CODES, "scrap reason")
        if scrap_reason
        else None
    )
    if quantity_scrap > 0 and reason is None:
        raise ValidationError("scrap at shakeout needs a reason code")
    if quantity_scrap == 0 and reason is not None:
        raise ValidationError("scrap reason given but scrap quantity is zero")
    with store.mutation(actor) as who:
        mold = molds.get_mold(store, mold_code)
        if mold["status"] != "poured":
            raise ConflictError(
                f"mold {mold['code']} is {mold['status']}; only poured molds shake out"
            )
        if quantity_good + quantity_scrap != mold["cavities"]:
            raise ValidationError(
                f"good {quantity_good} + scrap {quantity_scrap} does not account for "
                f"mold {mold['code']} cavities {mold['cavities']}"
            )
        stamp = at or utc_now()
        status = "in_route" if quantity_good > 0 else "scrapped"
        lot_id = store.insert_unique(
            "INSERT INTO lots (code, mold_id, order_id, heat_id, quantity_good, "
            "quantity_scrap, scrap_reason, status, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                mold["id"],
                mold["order_id"],
                mold["heat_id"],
                quantity_good,
                quantity_scrap,
                reason,
                status,
                stamp,
            ),
            "lot",
            code,
        )
        _create_route_steps(store, lot_id, who, stamp)
        if quantity_scrap > 0 and reason is not None:
            scrap_costs.record_scrap_event(
                store, lot_id, quantity_scrap, reason, "shakeout", who, at=stamp
            )
        molds.transition_mold(store, who, mold["code"], "shakeout")
        molds.transition_mold(store, who, mold["code"], "closed")
        store.audit(
            who,
            "shakeout",
            "lot",
            code,
            f"mold={mold['code']} good={quantity_good} scrap={quantity_scrap}",
        )
    return get_lot(store, code)


def get_lot(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "lot code")
    row = store.one_or_raise(_SELECT + "WHERE l.code = ?", (code,), "lot", code)
    row = _with_lot_scrap_share(row)
    row["route"] = store.rows(
        "SELECT step, sequence, attempt, status, operator, started_at, completed_at, "
        "duration_minutes, reason_code FROM route_steps WHERE lot_id = ? "
        "ORDER BY attempt, sequence",
        (row["id"],),
    )
    current = [s for s in row["route"] if s["status"] in ("pending", "in_progress")]
    row["current_step"] = current[0]["step"] if current and row["status"] == "in_route" else None
    return row


def list_lots(
    store: Store,
    *,
    status: str | None = None,
    order_code: str | None = None,
    heat_code: str | None = None,
) -> list[dict[str, Any]]:
    rows = store.filtered(
        _SELECT,
        [
            specs.member_filter("l.status = ?", status, specs.LOT_STATUSES, "status"),
            code_filter("o.code = ?", order_code, "order code"),
            code_filter("h.code = ?", heat_code, "heat code"),
        ],
        "l.code",
    )
    return [_with_lot_scrap_share(r) for r in rows]
