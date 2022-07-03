"""Ladles: the vessels that carry molten metal from furnace to mold.

A ladle has a capacity, a refractory lining life counted in pours, and a
preheat record. Pouring from a cold or worn-out ladle is refused by the
pouring rules, which read the state recorded here."""

import sqlite3
from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_actor, clean_code, clean_text, require_positive


def create_ladle(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    capacity_g: int,
    lining_limit: int | None = None,
) -> dict[str, Any]:
    who = clean_actor(actor)
    code = clean_code(code, "ladle code")
    name = clean_text(name, "ladle name")
    require_positive(capacity_g, "ladle capacity")
    if lining_limit is not None:
        require_positive(lining_limit, "lining limit")
    with store.transaction():
        try:
            store.conn.execute(
                "INSERT INTO ladles (code, name, capacity_g, lining_limit, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (code, name, capacity_g, lining_limit, utc_now()),
            )
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"ladle code already exists: {code}") from exc
        store.audit(who, "create", "ladle", code, f"capacity={capacity_g}g")
    return get_ladle(store, code)


def get_ladle(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "ladle code")
    row = store.one("SELECT * FROM ladles WHERE code = ?", (code,))
    if row is None:
        raise NotFoundError(f"ladle not found: {code}")
    row["lining_remaining"] = (
        row["lining_limit"] - row["lining_heats"] if row["lining_limit"] is not None else None
    )
    return row


def list_ladles(store: Store, status: str | None = None) -> list[dict[str, Any]]:
    s = specs.check_member(status, specs.LADLE_STATUSES, "status") if status else None
    rows = store.rows(
        "SELECT l.*, COUNT(p.id) AS pours FROM ladles l "
        "LEFT JOIN pours p ON p.ladle_id = l.id "
        "WHERE (? IS NULL OR l.status = ?) GROUP BY l.id ORDER BY l.code",
        (s, s),
    )
    for row in rows:
        row["lining_remaining"] = (
            row["lining_limit"] - row["lining_heats"] if row["lining_limit"] is not None else None
        )
    return rows


def set_ladle_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    """Status changes mirror furnaces: retired is final, and returning from
    relining resets the lining counter. in_use is set by pouring, not here."""
    who = clean_actor(actor)
    status = specs.check_member(status, specs.LADLE_STATUSES, "status")
    if status == "in_use":
        raise ValidationError("a ladle becomes in_use by starting a pour, not by set-status")
    with store.transaction():
        ladle = get_ladle(store, code)
        if ladle["status"] == status:
            raise ConflictError(f"ladle {ladle['code']} is already {status}")
        if ladle["status"] == "retired":
            raise ConflictError(f"ladle {ladle['code']} is retired")
        if ladle["status"] == "in_use":
            raise ConflictError(f"ladle {ladle['code']} is in use; finish the pour first")
        reset = ladle["status"] == "relining" and status == "available"
        store.conn.execute(
            "UPDATE ladles SET status = ?, lining_heats = ? WHERE id = ?",
            (status, 0 if reset else ladle["lining_heats"], ladle["id"]),
        )
        store.audit(who, "set_status", "ladle", ladle["code"], f"status={status}")
    return get_ladle(store, code)


def record_preheat(
    store: Store, actor: str | None, code: str, temp_c: int, at: str | None = None
) -> dict[str, Any]:
    """Record a ladle preheat. A ladle that has never been preheated, or was
    relined since, must be preheated before the next pour."""
    who = clean_actor(actor)
    if not (0 < temp_c <= 2000):
        raise ValidationError(f"preheat temperature must be 1..2000 C, got {temp_c}")
    with store.transaction():
        ladle = get_ladle(store, code)
        if ladle["status"] not in ("available", "maintenance"):
            raise ConflictError(f"ladle {ladle['code']} is {ladle['status']}; cannot preheat")
        store.conn.execute(
            "UPDATE ladles SET preheat_temp_c = ?, last_preheat_at = ? WHERE id = ?",
            (temp_c, at or utc_now(), ladle["id"]),
        )
        store.audit(who, "preheat", "ladle", ladle["code"], f"{temp_c}C")
    return get_ladle(store, code)


def require_pourable(store: Store, code: str) -> dict[str, Any]:
    """A ladle may pour only when available, preheated, and within lining life."""
    ladle = get_ladle(store, code)
    if ladle["status"] != "available":
        raise ConflictError(f"ladle {ladle['code']} is {ladle['status']}, not available")
    if ladle["lining_remaining"] is not None and ladle["lining_remaining"] <= 0:
        raise ConflictError(
            f"ladle {ladle['code']} lining is exhausted "
            f"({ladle['lining_heats']}/{ladle['lining_limit']} pours); reline first"
        )
    if ladle["last_preheat_at"] is None:
        raise ConflictError(f"ladle {ladle['code']} has not been preheated")
    return ladle


def record_pour_on_lining(store: Store, ladle_id: int) -> None:
    """Called inside the pour transaction when a pour completes. The lining
    wears and the preheat is spent, so the next pour needs a fresh preheat."""
    store.conn.execute(
        "UPDATE ladles SET lining_heats = lining_heats + 1, last_preheat_at = NULL, "
        "preheat_temp_c = NULL, status = 'available' WHERE id = ?",
        (ladle_id,),
    )
