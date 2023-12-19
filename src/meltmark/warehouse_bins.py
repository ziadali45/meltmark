"""Warehouse bins: the physical shelf locations finished castings sit
in. A bin's capacity is a hard ceiling; blocked bins accept nothing
new and a bin still holding castings cannot retire. Stock movement
itself lives in warehouse.py; this module owns the bins and their
load arithmetic, which putaway and moves consult."""

from typing import Any

from meltmark import specs, transitions
from meltmark.errors import ConflictError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, require_non_negative, require_positive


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


def _decorate(row: dict[str, Any], used: int) -> dict[str, Any]:
    row["used_units"] = used
    row["free_units"] = int(row["capacity_units"]) - used
    row["utilisation_bp"] = used * 10_000 // int(row["capacity_units"])
    return row


def get_bin(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT * FROM warehouse_bins WHERE code = ?", code, "warehouse bin", "bin code"
    )
    return _decorate(row, bin_load(store, int(row["id"])))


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
    return [_decorate(row, loads.get(int(row["id"]), 0)) for row in rows]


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
