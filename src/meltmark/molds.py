"""Molds: one prepared sand mold for an order, made from a pattern.

Mass arithmetic is exact integer grams. A mold needs, per pour,
cavities * casting weight plus gating and riser allowances; that total is
what a heat must supply and what yield is measured against. The casting
weight is snapshotted from the order so later order edits cannot rewrite
what a prepared mold was made for."""

import sqlite3
from typing import Any

from meltmark import heats, orders, specs, tooling
from meltmark.errors import ConflictError, NotFoundError, TransitionError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_actor, clean_code, require_non_negative, require_positive

_SELECT = (
    "SELECT m.*, o.code AS order_code, o.part_number, a.code AS alloy_code, "
    "t.code AS pattern_code, h.code AS heat_code FROM molds m "
    "JOIN orders o ON o.id = m.order_id JOIN alloys a ON a.id = m.alloy_id "
    "LEFT JOIN tooling t ON t.id = m.pattern_id LEFT JOIN heats h ON h.id = m.heat_id "
)


def _decorate(row: dict[str, Any]) -> dict[str, Any]:
    row["casting_total_g"] = row["cavities"] * row["casting_g"]
    row["required_g"] = row["casting_total_g"] + row["gating_g"] + row["riser_g"]
    # Yield is good casting mass over metal the mold needs; gating and
    # risers come back as returns, so they are the difference from 100%.
    row["yield_bp"] = row["casting_total_g"] * 10_000 // row["required_g"]
    row["allowed_transitions"] = list(specs.MOLD_TRANSITIONS[row["status"]])
    return row


def create_mold(
    store: Store,
    actor: str | None,
    code: str,
    order_code: str,
    pattern_code: str | None = None,
    cavities: int | None = None,
    gating_g: int = 0,
    riser_g: int = 0,
) -> dict[str, Any]:
    """Prepare a mold for a confirmed or in-production order. Cavities
    default to the pattern's cavity count; an explicit count may differ
    (a pattern run with blocked cavities) but must be positive."""
    who = clean_actor(actor)
    code = clean_code(code, "mold code")
    require_non_negative(gating_g, "gating mass")
    require_non_negative(riser_g, "riser mass")
    if cavities is not None:
        require_positive(cavities, "cavities")
    with store.transaction():
        order = orders.get_order(store, order_code)
        if order["status"] not in ("confirmed", "in_production"):
            raise ConflictError(
                f"order {order['code']} is {order['status']}; molds need a confirmed order"
            )
        pattern_id: int | None = None
        pattern_cavities = 1
        chosen = pattern_code or order["tooling_code"]
        if chosen:
            pattern = tooling.get_tooling(store, chosen)
            if pattern["kind"] != "pattern":
                raise ValidationError(f"tooling {pattern['code']} is a core box, not a pattern")
            if pattern["status"] != "available":
                raise ConflictError(f"pattern {pattern['code']} is {pattern['status']}")
            if pattern["alloy_id"] is not None and pattern["alloy_id"] != order["alloy_id"]:
                raise ConflictError(
                    f"pattern {pattern['code']} is tied to alloy {pattern['alloy_code']}, "
                    f"not {order['alloy_code']}"
                )
            pattern_id = pattern["id"]
            pattern_cavities = pattern["cavities"]
        try:
            store.conn.execute(
                "INSERT INTO molds (code, order_id, pattern_id, alloy_id, cavities, "
                "casting_g, gating_g, riser_g, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    code,
                    order["id"],
                    pattern_id,
                    order["alloy_id"],
                    cavities if cavities is not None else pattern_cavities,
                    order["casting_weight_g"],
                    gating_g,
                    riser_g,
                    utc_now(),
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"mold code already exists: {code}") from exc
        store.audit(who, "create", "mold", code, f"order={order['code']}")
    return get_mold(store, code)


def get_mold(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "mold code")
    row = store.one(_SELECT + "WHERE m.code = ?", (code,))
    if row is None:
        raise NotFoundError(f"mold not found: {code}")
    return _decorate(row)


def list_molds(
    store: Store,
    status: str | None = None,
    order_code: str | None = None,
    heat_code: str | None = None,
) -> list[dict[str, Any]]:
    s = specs.check_member(status, specs.MOLD_STATUSES, "status") if status else None
    order = clean_code(order_code, "order code") if order_code else None
    heat = clean_code(heat_code, "heat code") if heat_code else None
    rows = store.rows(
        _SELECT + "WHERE (? IS NULL OR m.status = ?) AND (? IS NULL OR o.code = ?) "
        "AND (? IS NULL OR h.code = ?) ORDER BY m.code",
        (s, s, order, order, heat, heat),
    )
    return [_decorate(r) for r in rows]


def allocated_g(store: Store, heat_id: int) -> int:
    """Metal already promised to prepared/poured molds of one heat, in grams.
    Scrapped molds release their allocation; closed molds already consumed it
    but their pour is finished, so only live states count here."""
    row = store.one(
        "SELECT COALESCE(SUM(cavities * casting_g + gating_g + riser_g), 0) AS g "
        "FROM molds WHERE heat_id = ? AND status IN ('prepared', 'poured', 'shakeout')",
        (heat_id,),
    )
    assert row is not None
    return int(row["g"])


def allocate_mold(
    store: Store, actor: str | None, mold_code: str, heat_code: str
) -> dict[str, Any]:
    """Promise a prepared mold's required metal from a heat. The heat must be
    the mold's alloy, still planned or melted, and its charge must cover
    every live allocation including this one — re-read inside the lock."""
    who = clean_actor(actor)
    with store.transaction():
        mold = get_mold(store, mold_code)
        if mold["status"] != "prepared":
            raise ConflictError(f"mold {mold['code']} is {mold['status']}, not prepared")
        if mold["heat_id"] is not None:
            raise ConflictError(
                f"mold {mold['code']} is already allocated to heat {mold['heat_code']}"
            )
        heat = heats.get_heat(store, heat_code)
        if heat["status"] not in ("planned", "melted"):
            raise ConflictError(f"heat {heat['code']} is {heat['status']}; allocation is closed")
        if heat["alloy_id"] != mold["alloy_id"]:
            raise ConflictError(
                f"heat {heat['code']} is alloy {heat['alloy_code']}, "
                f"mold needs {mold['alloy_code']}"
            )
        promised = allocated_g(store, heat["id"]) + mold["required_g"]
        if promised > heat["charge_mass_g"]:
            raise ConflictError(
                f"allocating mold {mold['code']} needs {mold['required_g']} g; "
                f"heat {heat['code']} charge {heat['charge_mass_g']} g cannot cover "
                f"{promised} g of allocations"
            )
        store.conn.execute("UPDATE molds SET heat_id = ? WHERE id = ?", (heat["id"], mold["id"]))
        store.audit(
            who, "allocate", "mold", mold["code"], f"heat={heat['code']} {mold['required_g']}g"
        )
    return get_mold(store, mold_code)


def deallocate_mold(store: Store, actor: str | None, mold_code: str) -> dict[str, Any]:
    """Release a prepared mold's heat allocation before it is poured."""
    who = clean_actor(actor)
    with store.transaction():
        mold = get_mold(store, mold_code)
        if mold["heat_id"] is None:
            raise ConflictError(f"mold {mold['code']} is not allocated to a heat")
        if mold["status"] != "prepared":
            raise ConflictError(f"mold {mold['code']} is {mold['status']}; too late to release")
        store.conn.execute("UPDATE molds SET heat_id = NULL WHERE id = ?", (mold["id"],))
        store.audit(who, "deallocate", "mold", mold["code"], f"heat={mold['heat_code']}")
    return get_mold(store, mold_code)


def transition_mold(
    store: Store,
    actor: str | None,
    mold_code: str,
    target: str,
    poured_g: int | None = None,
) -> dict[str, Any]:
    """Move a mold through prepared -> poured -> shakeout -> closed, or scrap
    it. Pouring needs a heat allocation and records the actual poured mass,
    which may differ from the requirement but never be non-positive."""
    who = clean_actor(actor)
    target = specs.check_member(target, specs.MOLD_STATUSES, "status")
    if target == "poured":
        if poured_g is None:
            raise ValidationError("pouring a mold needs its poured mass")
        require_positive(poured_g, "poured mass")
    elif poured_g is not None:
        raise ValidationError("poured mass only applies when pouring")
    with store.transaction():
        mold = get_mold(store, mold_code)
        allowed = specs.MOLD_TRANSITIONS[mold["status"]]
        if target not in allowed:
            raise TransitionError(
                f"mold {mold['code']} cannot go {mold['status']} -> {target}; "
                f"allowed: {', '.join(allowed) or 'none (terminal)'}"
            )
        if target == "poured" and mold["heat_id"] is None:
            raise ConflictError(f"mold {mold['code']} has no heat allocation to pour from")
        stamp = utc_now()
        store.conn.execute(
            "UPDATE molds SET status = ?, "
            "poured_g = CASE WHEN ? = 'poured' THEN ? ELSE poured_g END, "
            "poured_at = CASE WHEN ? = 'poured' THEN ? ELSE poured_at END, "
            "shakeout_at = CASE WHEN ? = 'shakeout' THEN ? ELSE shakeout_at END "
            "WHERE id = ?",
            (target, target, poured_g, target, stamp, target, stamp, mold["id"]),
        )
        store.audit(who, "transition", "mold", mold["code"], f"{mold['status']} -> {target}")
    return get_mold(store, mold_code)
