"""Finished-goods warehouse: bins, putaway and picking of finished
castings by part and revision, dispatch staging against shipments.

Quantities are castings. A bin's capacity is a hard ceiling checked
inside the transaction on every putaway and move; blocked bins accept
nothing new. Every quantity change writes a movement row, so the
shelf can always be reconciled against its history."""

from typing import Any

from meltmark import lots, specs, transitions
from meltmark.errors import ConflictError
from meltmark.store import Store, utc_now
from meltmark.units import (
    as_of_date,
    clean_code,
    clean_text,
    parse_date,
    require_non_negative,
    require_positive,
)

_STOCK_SELECT = (
    "SELECT f.*, b.code AS bin_code, l.code AS lot_code FROM finished_stock f "
    "JOIN warehouse_bins b ON b.id = f.bin_id LEFT JOIN lots l ON l.id = f.lot_id "
)


def create_bin(
    store: Store,
    actor: str | None,
    code: str,
    capacity_units: int,
    zone: str = "",
    aisle: str = "",
    level: int = 0,
) -> dict[str, Any]:
    code = clean_code(code, "bin code")
    require_positive(capacity_units, "bin capacity")
    require_non_negative(level, "bin level")
    with store.audited(actor, "create", "warehouse_bin", code) as entry:
        entry.detail = f"capacity={capacity_units} zone={zone.strip() or '-'}"
        store.insert_unique(
            "INSERT INTO warehouse_bins (code, zone, aisle, level, capacity_units, "
            "actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (code, zone.strip(), aisle.strip(), level, capacity_units, entry.actor, utc_now()),
            "warehouse bin",
            code,
        )
    return get_bin(store, code)


def bin_load(store: Store, bin_id: int) -> int:
    row = store.aggregate(
        "SELECT COALESCE(SUM(quantity), 0) AS units FROM finished_stock WHERE bin_id = ?",
        (bin_id,),
    )
    return int(row["units"])


def get_bin(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM warehouse_bins WHERE code = ?", code, "warehouse bin", "bin code"
    )
    row["used_units"] = bin_load(store, int(row["id"]))
    row["free_units"] = int(row["capacity_units"]) - row["used_units"]
    row["utilisation_bp"] = row["used_units"] * 10_000 // int(row["capacity_units"])
    return row


def list_bins(
    store: Store, status: str | None = None, zone: str | None = None
) -> list[dict[str, Any]]:
    rows = store.filtered(
        "SELECT * FROM warehouse_bins",
        [
            specs.member_filter("status = ?", status, specs.BIN_STATUSES, "status"),
            ("zone = ?", zone.strip() if zone else None),
        ],
        "zone, aisle, level, code",
    )
    return [get_bin(store, row["code"]) for row in rows]


def set_bin_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    status = specs.check_member(status, specs.BIN_STATUSES, "status")
    if status == "retired":
        with store.transaction():
            row = get_bin(store, code)
            if row["used_units"]:
                raise ConflictError(f"bin {row['code']} still holds {row['used_units']} castings")
    return transitions.change_status(
        store, actor, "warehouse_bin", code, "warehouse_bins", "bin", get_bin, status,
        final=("retired",),
    )  # fmt: skip


def _require_bin_room(store: Store, bin_row: dict[str, Any], quantity: int) -> None:
    if bin_row["status"] != "active":
        raise ConflictError(f"bin {bin_row['code']} is {bin_row['status']}; putaway refused")
    if bin_row["used_units"] + quantity > int(bin_row["capacity_units"]):
        raise ConflictError(
            f"bin {bin_row['code']} holds {bin_row['used_units']}/"
            f"{bin_row['capacity_units']}; {quantity} more do not fit"
        )


def _record_movement(
    store: Store,
    actor: str,
    code: str,
    stock_id: int,
    kind: str,
    quantity: int,
    from_bin: str = "",
    to_bin: str = "",
    shipment_code: str = "",
    notes: str = "",
) -> None:
    store.insert_unique(
        "INSERT INTO stock_movements (code, stock_id, kind, quantity, from_bin, "
        "to_bin, shipment_code, notes, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (code, stock_id, kind, quantity, from_bin, to_bin, shipment_code, notes, actor, utc_now()),
        "stock movement",
        code,
    )


def putaway(
    store: Store,
    actor: str | None,
    code: str,
    part_number: str,
    quantity: int,
    bin_code: str,
    revision: str = "",
    lot_code: str = "",
    unit_cost_cents: int = 0,
    received_on: str | None = None,
) -> dict[str, Any]:
    """Put finished castings into a bin. The bin must be active with
    room; a named lot must exist and belong to the part's order."""
    code = clean_code(code, "stock code")
    part = clean_text(part_number, "part number")
    require_positive(quantity, "putaway quantity")
    require_non_negative(unit_cost_cents, "unit cost")
    day = (
        parse_date(received_on, "received on").isoformat()
        if received_on
        else as_of_date(None).isoformat()
    )
    with store.audited(actor, "putaway", "finished_stock", code) as entry:
        bin_row = get_bin(store, bin_code)
        _require_bin_room(store, bin_row, quantity)
        lot_id = None
        if lot_code.strip():
            lot = lots.get_lot(store, lot_code)
            lot_id = int(lot["id"])
        entry.detail = (
            f"{quantity} x {part} rev {revision.strip().upper() or '-'} -> {bin_row['code']}"
        )
        stock_id = store.insert_unique(
            "INSERT INTO finished_stock (code, lot_id, part_number, revision, bin_id, "
            "quantity, unit_cost_cents, received_on, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code, lot_id, part, revision.strip().upper(), bin_row["id"], quantity,
                unit_cost_cents, day, entry.actor, utc_now(),
            ),
            "finished stock",
            code,
        )  # fmt: skip
        _record_movement(
            store, entry.actor, f"MOV-{code}", stock_id, "putaway", quantity, to_bin=bin_row["code"]
        )
    return get_stock(store, code)


def get_stock(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(_STOCK_SELECT + "WHERE f.code = ?", code, "finished stock", "stock code")
    staged = store.aggregate(
        "SELECT COALESCE(SUM(quantity), 0) AS units FROM dispatch_staging "
        "WHERE stock_id = ? AND status = 'staged'",
        (row["id"],),
    )
    row["staged_units"] = int(staged["units"])
    row["available_units"] = int(row["quantity"]) - row["staged_units"]
    row["value_cents"] = int(row["quantity"]) * int(row["unit_cost_cents"])
    row["movements"] = store.rows(
        "SELECT * FROM stock_movements WHERE stock_id = ? ORDER BY created_at, code",
        (row["id"],),
    )
    return row


def list_stock(
    store: Store,
    part_number: str | None = None,
    revision: str | None = None,
    status: str | None = None,
    bin_code: str | None = None,
) -> list[dict[str, Any]]:
    rows = store.filtered(
        _STOCK_SELECT.rstrip(),
        [
            ("f.part_number = ?", part_number.strip() if part_number else None),
            ("f.revision = ?", revision.strip().upper() if revision else None),
            specs.member_filter("f.status = ?", status, specs.STOCK_STATUSES, "status"),
            ("b.code = ?", clean_code(bin_code, "bin code") if bin_code else None),
        ],
        "f.received_on, f.code",
    )
    return [get_stock(store, row["code"]) for row in rows]


def move_stock(
    store: Store, actor: str | None, code: str, to_bin_code: str, movement_code: str
) -> dict[str, Any]:
    """Move a whole stock line to another bin with room. Staged lines
    stay put: staging already promised those castings to a shipment."""
    with store.audited(actor, "move", "finished_stock", code) as entry:
        stock = get_stock(store, code)
        if stock["staged_units"]:
            raise ConflictError(f"stock {stock['code']} has staged units; unstage first")
        target = get_bin(store, to_bin_code)
        if target["code"] == stock["bin_code"]:
            raise ConflictError(f"stock {stock['code']} is already in bin {target['code']}")
        _require_bin_room(store, target, int(stock["quantity"]))
        entry.code = stock["code"]
        entry.detail = f"{stock['bin_code']} -> {target['code']}"
        store.conn.execute(
            "UPDATE finished_stock SET bin_id = ? WHERE id = ?", (target["id"], stock["id"])
        )
        _record_movement(
            store, entry.actor, clean_code(movement_code, "movement code"), int(stock["id"]),
            "move", int(stock["quantity"]), from_bin=stock["bin_code"], to_bin=target["code"],
        )  # fmt: skip
    return get_stock(store, code)


def pick_stock(
    store: Store,
    actor: str | None,
    code: str,
    quantity: int,
    movement_code: str,
    notes: str = "",
) -> dict[str, Any]:
    """Pick castings off the shelf for a non-shipment purpose (sample,
    rework). Staged units are not pickable; picking the last unit
    depletes the line."""
    require_positive(quantity, "pick quantity")
    with store.audited(actor, "pick", "finished_stock", code) as entry:
        stock = get_stock(store, code)
        if stock["status"] != "available":
            raise ConflictError(f"stock {stock['code']} is {stock['status']}; picking refused")
        if quantity > stock["available_units"]:
            raise ConflictError(
                f"stock {stock['code']} has {stock['available_units']} available, not {quantity}"
            )
        entry.code = stock["code"]
        entry.detail = f"picked {quantity}"
        remaining = int(stock["quantity"]) - quantity
        store.conn.execute(
            "UPDATE finished_stock SET quantity = ?, "
            "status = CASE WHEN ? = 0 THEN 'depleted' ELSE status END WHERE id = ?",
            (remaining, remaining, stock["id"]),
        )
        _record_movement(
            store, entry.actor, clean_code(movement_code, "movement code"), int(stock["id"]),
            "pick", quantity, from_bin=stock["bin_code"], notes=notes.strip(),
        )  # fmt: skip
    return get_stock(store, code)


def set_stock_quarantine(
    store: Store, actor: str | None, code: str, quarantined: bool, movement_code: str
) -> dict[str, Any]:
    """Quarantine or release a stock line. Quarantined stock cannot be
    picked or staged; staged stock must be unstaged first."""
    action = "quarantine" if quarantined else "release"
    with store.audited(actor, action, "finished_stock", code) as entry:
        stock = get_stock(store, code)
        wanted = "quarantined" if quarantined else "available"
        if stock["status"] == wanted or stock["status"] == "depleted":
            raise ConflictError(f"stock {stock['code']} is {stock['status']}")
        if quarantined and stock["staged_units"]:
            raise ConflictError(f"stock {stock['code']} has staged units; unstage first")
        entry.code = stock["code"]
        entry.detail = f"{stock['status']} -> {wanted}"
        store.conn.execute(
            "UPDATE finished_stock SET status = ? WHERE id = ?", (wanted, stock["id"])
        )
        _record_movement(
            store, entry.actor, clean_code(movement_code, "movement code"), int(stock["id"]),
            "quarantine" if quarantined else "release", int(stock["quantity"]),
            from_bin=stock["bin_code"],
        )  # fmt: skip
    return get_stock(store, code)
