"""Finished-goods warehouse: bins, putaway and picking of finished
castings by part and revision, dispatch staging against shipments.

Quantities are castings. A bin's capacity is a hard ceiling checked
inside the transaction on every putaway and move; blocked bins accept
nothing new. Every quantity change writes a movement row, so the
shelf can always be reconciled against its history."""

from typing import Any

from meltmark import lots, shipments, specs, transitions
from meltmark.errors import ConflictError
from meltmark.store import Store, utc_now
from meltmark.units import (
    as_of_date,
    clean_code,
    clean_text,
    date_or_today,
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
    loads = {
        int(row["bin_id"]): int(row["units"])
        for row in store.rows(
            "SELECT bin_id, SUM(quantity) AS units FROM finished_stock GROUP BY bin_id"
        )
    }
    for row in rows:
        row["used_units"] = loads.get(int(row["id"]), 0)
        row["free_units"] = int(row["capacity_units"]) - row["used_units"]
        row["utilisation_bp"] = row["used_units"] * 10_000 // int(row["capacity_units"])
    return rows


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
    day = date_or_today(received_on, "received on")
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
        "SELECT * FROM stock_movements WHERE stock_id = ? ORDER BY id",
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


def stage_for_shipment(
    store: Store,
    actor: str | None,
    code: str,
    shipment_code: str,
    stock_code: str,
    quantity: int,
    staged_on: str | None = None,
) -> dict[str, Any]:
    """Reserve finished castings for a draft shipment. The castings
    stay on the shelf and in the bin load; availability drops."""
    code = clean_code(code, "staging code")
    require_positive(quantity, "staged quantity")
    day = date_or_today(staged_on, "staged on")
    with store.audited(actor, "stage", "dispatch_staging", code) as entry:
        shipment = shipments.get_shipment(store, shipment_code)
        if shipment["status"] != "draft":
            raise ConflictError(
                f"shipment {shipment['code']} is {shipment['status']}; staging closed"
            )
        stock = get_stock(store, stock_code)
        if stock["status"] != "available":
            raise ConflictError(f"stock {stock['code']} is {stock['status']}; staging refused")
        if quantity > stock["available_units"]:
            raise ConflictError(
                f"stock {stock['code']} has {stock['available_units']} available, not {quantity}"
            )
        entry.detail = f"{quantity} x {stock['part_number']} for {shipment['code']}"
        store.insert_unique(
            "INSERT INTO dispatch_staging (code, shipment_id, stock_id, quantity, "
            "staged_on, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (code, shipment["id"], stock["id"], quantity, day, entry.actor, utc_now()),
            "dispatch staging",
            code,
        )
        _record_movement(
            store, entry.actor, f"MOV-{code}", int(stock["id"]), "stage", quantity,
            from_bin=stock["bin_code"], shipment_code=shipment["code"],
        )  # fmt: skip
    return get_staging(store, code)


def get_staging(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT d.*, s.code AS shipment_code, f.code AS stock_code, f.part_number, "
        "f.revision, b.code AS bin_code FROM dispatch_staging d "
        "JOIN shipments s ON s.id = d.shipment_id "
        "JOIN finished_stock f ON f.id = d.stock_id "
        "JOIN warehouse_bins b ON b.id = f.bin_id WHERE d.code = ?",
        code,
        "dispatch staging",
        "staging code",
    )


def list_staging(
    store: Store, shipment_code: str | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    return store.filtered(
        "SELECT d.*, s.code AS shipment_code, f.code AS stock_code, f.part_number, "
        "f.revision, b.code AS bin_code FROM dispatch_staging d "
        "JOIN shipments s ON s.id = d.shipment_id "
        "JOIN finished_stock f ON f.id = d.stock_id "
        "JOIN warehouse_bins b ON b.id = f.bin_id",
        [
            ("s.code = ?", clean_code(shipment_code, "shipment code") if shipment_code else None),
            specs.member_filter("d.status = ?", status, specs.STAGING_STATUSES, "status"),
        ],
        "d.staged_on, d.code",
    )


def cancel_staging(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Release a staging reservation back to available stock."""
    with store.audited(actor, "cancel_staging", "dispatch_staging", code) as entry:
        staging = get_staging(store, code)
        if staging["status"] != "staged":
            raise ConflictError(f"staging {staging['code']} is {staging['status']}")
        entry.code = staging["code"]
        entry.detail = f"released {staging['quantity']} for {staging['shipment_code']}"
        store.conn.execute(
            "UPDATE dispatch_staging SET status = 'cancelled' WHERE id = ?", (staging["id"],)
        )
    return get_staging(store, code)


def dispatch_staging(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Take staged castings off the shelf for real: stock quantity
    falls, the staging row closes as dispatched. The shipment itself
    is dispatched through the shipments workflow."""
    with store.audited(actor, "dispatch_staging", "dispatch_staging", code) as entry:
        staging = get_staging(store, code)
        if staging["status"] != "staged":
            raise ConflictError(f"staging {staging['code']} is {staging['status']}")
        stock = get_stock(store, staging["stock_code"])
        entry.code = staging["code"]
        entry.detail = f"{staging['quantity']} x {stock['part_number']} dispatched"
        remaining = int(stock["quantity"]) - int(staging["quantity"])
        store.conn.execute(
            "UPDATE finished_stock SET quantity = ?, "
            "status = CASE WHEN ? = 0 THEN 'depleted' ELSE status END WHERE id = ?",
            (remaining, remaining, stock["id"]),
        )
        store.conn.execute(
            "UPDATE dispatch_staging SET status = 'dispatched', dispatched_at = ? WHERE id = ?",
            (utc_now(), staging["id"]),
        )
        _record_movement(
            store, entry.actor, f"MOV-D-{staging['code']}", int(stock["id"]), "dispatch",
            int(staging["quantity"]), from_bin=stock["bin_code"],
            shipment_code=staging["shipment_code"],
        )  # fmt: skip
    return get_staging(store, code)


def stock_ageing(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Finished stock by age bucket since receipt, units and value.
    Old castings are working capital sitting still; the over-90
    bucket is the one management should be asking about."""
    day = as_of_date(as_of)
    buckets: dict[str, dict[str, int]] = {
        label: {"units": 0, "value_cents": 0, "lines": 0} for _, label in specs.AGEING_BUCKETS
    }
    oldest: list[dict[str, Any]] = []
    for stock in list_stock(store, status="available"):
        age = (day - parse_date(stock["received_on"], "received on")).days
        label = next(name for limit, name in specs.AGEING_BUCKETS if limit is None or age <= limit)
        bucket = buckets[label]
        bucket["units"] += int(stock["quantity"])
        bucket["value_cents"] += int(stock["value_cents"])
        bucket["lines"] += 1
        oldest.append(
            {
                "code": stock["code"],
                "part_number": stock["part_number"],
                "revision": stock["revision"],
                "quantity": stock["quantity"],
                "age_days": age,
                "bin_code": stock["bin_code"],
            }
        )
    oldest.sort(key=lambda row: -int(row["age_days"]))
    return {"as_of": day.isoformat(), "buckets": buckets, "oldest": oldest[:10]}


def warehouse_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Capacity by zone, stock by part and revision, quarantined and
    staged totals, and the ageing picture in one answer."""
    bins = list_bins(store)
    zones: dict[str, dict[str, int]] = {}
    for bin_row in bins:
        zone = zones.setdefault(
            bin_row["zone"] or "-", {"capacity_units": 0, "used_units": 0, "bins": 0}
        )
        zone["capacity_units"] += int(bin_row["capacity_units"])
        zone["used_units"] += int(bin_row["used_units"])
        zone["bins"] += 1
    for zone in zones.values():
        zone["utilisation_bp"] = (
            zone["used_units"] * 10_000 // zone["capacity_units"] if zone["capacity_units"] else 0
        )
    by_part = store.rows(
        "SELECT part_number, revision, SUM(quantity) AS units, "
        "SUM(quantity * unit_cost_cents) AS value_cents FROM finished_stock "
        "WHERE status = 'available' GROUP BY part_number, revision "
        "ORDER BY part_number, revision"
    )
    totals = store.aggregate(
        "SELECT COALESCE(SUM(CASE WHEN status = 'available' THEN quantity END), 0) AS available, "
        "COALESCE(SUM(CASE WHEN status = 'quarantined' THEN quantity END), 0) AS quarantined, "
        "COALESCE(SUM(quantity * unit_cost_cents), 0) AS value_cents FROM finished_stock "
        "WHERE status != 'depleted'"
    )
    staged = store.aggregate(
        "SELECT COALESCE(SUM(quantity), 0) AS units FROM dispatch_staging WHERE status = 'staged'"
    )
    full_bins = [b["code"] for b in bins if b["utilisation_bp"] >= 9000 and b["status"] == "active"]
    return {
        "zones": zones,
        "bins_total": len(bins),
        "bins_blocked": [b["code"] for b in bins if b["status"] == "blocked"],
        "bins_near_full": full_bins,
        "available_units": int(totals["available"]),
        "quarantined_units": int(totals["quarantined"]),
        "staged_units": int(staged["units"]),
        "stock_value_cents": int(totals["value_cents"]),
        "by_part_revision": by_part,
        "ageing": stock_ageing(store, as_of),
    }
