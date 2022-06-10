"""Furnaces with capacity and refractory lining life."""

import sqlite3
from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, NotFoundError
from meltmark.store import Store, utc_now
from meltmark.units import clean_actor, clean_code, clean_text, require_positive


def create_furnace(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    kind: str,
    capacity_g: int,
    lining_limit: int | None = None,
) -> dict[str, Any]:
    who = clean_actor(actor)
    code = clean_code(code, "furnace code")
    name = clean_text(name, "furnace name")
    kind = specs.check_member(kind, specs.FURNACE_KINDS, "kind")
    require_positive(capacity_g, "furnace capacity")
    if lining_limit is not None:
        require_positive(lining_limit, "lining limit")
    with store.transaction():
        try:
            store.conn.execute(
                "INSERT INTO furnaces (code, name, kind, capacity_g, lining_limit, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (code, name, kind, capacity_g, lining_limit, utc_now()),
            )
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"furnace code already exists: {code}") from exc
        store.audit(who, "create", "furnace", code, f"kind={kind}")
    return get_furnace(store, code)


def get_furnace(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "furnace code")
    row = store.one("SELECT * FROM furnaces WHERE code = ?", (code,))
    if row is None:
        raise NotFoundError(f"furnace not found: {code}")
    row["lining_remaining"] = (
        row["lining_limit"] - row["lining_heats"] if row["lining_limit"] is not None else None
    )
    return row


def require_available(store: Store, code: str) -> dict[str, Any]:
    furnace = get_furnace(store, code)
    if furnace["status"] != "available":
        raise ConflictError(f"furnace {furnace['code']} is {furnace['status']}, not available")
    if furnace["lining_remaining"] is not None and furnace["lining_remaining"] <= 0:
        raise ConflictError(
            f"furnace {furnace['code']} lining is exhausted "
            f"({furnace['lining_heats']}/{furnace['lining_limit']} heats); reline first"
        )
    return furnace


def list_furnaces(store: Store, status: str | None = None) -> list[dict[str, Any]]:
    s = specs.check_member(status, specs.FURNACE_STATUSES, "status") if status else None
    rows = store.rows(
        "SELECT f.*, COUNT(h.id) AS heats FROM furnaces f "
        "LEFT JOIN heats h ON h.furnace_id = f.id "
        "WHERE (? IS NULL OR f.status = ?) GROUP BY f.id ORDER BY f.code",
        (s, s),
    )
    for row in rows:
        row["lining_remaining"] = (
            row["lining_limit"] - row["lining_heats"] if row["lining_limit"] is not None else None
        )
    return rows


def set_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    who = clean_actor(actor)
    status = specs.check_member(status, specs.FURNACE_STATUSES, "status")
    with store.transaction():
        furnace = get_furnace(store, code)
        if furnace["status"] == status:
            raise ConflictError(f"furnace {furnace['code']} is already {status}")
        if furnace["status"] == "retired":
            raise ConflictError(f"furnace {furnace['code']} is retired")
        # Returning from relining resets the lining counter: that is the point
        # of the reline, and doing it anywhere else would hide wear.
        reset = furnace["status"] == "relining" and status == "available"
        store.conn.execute(
            "UPDATE furnaces SET status = ?, lining_heats = ? WHERE id = ?",
            (status, 0 if reset else furnace["lining_heats"], furnace["id"]),
        )
        store.audit(who, "set_status", "furnace", furnace["code"], f"status={status}")
    return get_furnace(store, code)


def record_heat_on_lining(store: Store, furnace_id: int) -> None:
    """Called inside the heat transaction when a heat is melted."""
    store.conn.execute(
        "UPDATE furnaces SET lining_heats = lining_heats + 1 WHERE id = ?", (furnace_id,)
    )
