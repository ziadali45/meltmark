"""Core production: batches of sand cores made in a core box for one mold.

Sand and binder are recorded per batch in exact grams; binder share is
derived in basis points so a recipe drift is visible without storing a
rounded percentage."""

import sqlite3
from typing import Any

from meltmark import molds, specs, tooling
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_actor, clean_code, require_non_negative, require_positive

_SELECT = (
    "SELECT c.*, m.code AS mold_code, t.code AS core_box_code FROM cores c "
    "JOIN molds m ON m.id = c.mold_id LEFT JOIN tooling t ON t.id = c.core_box_id "
)


def _decorate(row: dict[str, Any]) -> dict[str, Any]:
    total = row["sand_g"] + row["binder_g"]
    row["total_g"] = total
    row["binder_bp"] = row["binder_g"] * 10_000 // total if total else 0
    row["sand_per_core_g"] = row["sand_g"] // row["quantity"]
    row["sand_remainder_g"] = row["sand_g"] % row["quantity"]
    return row


def create_cores(
    store: Store,
    actor: str | None,
    code: str,
    mold_code: str,
    quantity: int,
    sand_g: int,
    binder_g: int,
    binder_kind: str,
    core_box_code: str | None = None,
) -> dict[str, Any]:
    """Make a batch of cores for a prepared mold. Binder cannot exceed the
    sand it binds, and a named core box must really be one and available."""
    who = clean_actor(actor)
    code = clean_code(code, "core batch code")
    require_positive(quantity, "core quantity")
    require_positive(sand_g, "sand mass")
    require_non_negative(binder_g, "binder mass")
    binder_kind = specs.check_member(binder_kind, specs.BINDER_KINDS, "binder kind")
    if binder_g > sand_g:
        raise ValidationError(f"binder {binder_g} g exceeds sand {sand_g} g")
    with store.transaction():
        mold = molds.get_mold(store, mold_code)
        if mold["status"] != "prepared":
            raise ConflictError(
                f"mold {mold['code']} is {mold['status']}; cores go into prepared molds"
            )
        core_box_id: int | None = None
        if core_box_code:
            box = tooling.get_tooling(store, core_box_code)
            if box["kind"] != "core_box":
                raise ValidationError(f"tooling {box['code']} is a pattern, not a core box")
            if box["status"] != "available":
                raise ConflictError(f"core box {box['code']} is {box['status']}")
            core_box_id = box["id"]
        try:
            store.conn.execute(
                "INSERT INTO cores (code, mold_id, core_box_id, quantity, sand_g, "
                "binder_g, binder_kind, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (code, mold["id"], core_box_id, quantity, sand_g, binder_g, binder_kind, utc_now()),
            )
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"core batch code already exists: {code}") from exc
        store.audit(who, "create", "core", code, f"mold={mold['code']} qty={quantity}")
    return get_cores(store, code)


def get_cores(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "core batch code")
    row = store.one(_SELECT + "WHERE c.code = ?", (code,))
    if row is None:
        raise NotFoundError(f"core batch not found: {code}")
    return _decorate(row)


def list_cores(
    store: Store, mold_code: str | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    s = specs.check_member(status, specs.CORE_STATUSES, "status") if status else None
    mold = clean_code(mold_code, "mold code") if mold_code else None
    rows = store.rows(
        _SELECT + "WHERE (? IS NULL OR m.code = ?) AND (? IS NULL OR c.status = ?) ORDER BY c.code",
        (mold, mold, s, s),
    )
    return [_decorate(r) for r in rows]


def set_core_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    """made -> installed (into its mold) or scrapped; installed cores are
    consumed by the pour and cannot change state again."""
    who = clean_actor(actor)
    status = specs.check_member(status, specs.CORE_STATUSES, "status")
    with store.transaction():
        batch = get_cores(store, code)
        if batch["status"] != "made":
            raise ConflictError(f"core batch {batch['code']} is {batch['status']}; final")
        if status == "made":
            raise ConflictError(f"core batch {batch['code']} is already made")
        if status == "installed":
            mold = molds.get_mold(store, batch["mold_code"])
            if mold["status"] != "prepared":
                raise ConflictError(
                    f"mold {mold['code']} is {mold['status']}; cores can no longer be installed"
                )
        store.conn.execute("UPDATE cores SET status = ? WHERE id = ?", (status, batch["id"]))
        store.audit(who, "set_status", "core", batch["code"], f"status={status}")
    return get_cores(store, code)


def mold_core_totals(store: Store, mold_code: str) -> dict[str, Any]:
    """Sand/binder totals for one mold, aggregated in SQL."""
    mold = molds.get_mold(store, mold_code)
    row = store.one(
        "SELECT COUNT(*) AS batches, COALESCE(SUM(quantity), 0) AS cores, "
        "COALESCE(SUM(sand_g), 0) AS sand_g, COALESCE(SUM(binder_g), 0) AS binder_g "
        "FROM cores WHERE mold_id = ? AND status != 'scrapped'",
        (mold["id"],),
    )
    assert row is not None
    return {"mold_code": mold["code"], **row}
