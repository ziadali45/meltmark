"""Finished stock ageing: castings sitting in bins tie up cash and
hide quality escapes.

Available stock is bucketed by days since receipt with its tied-up
value; the oldest lines are named so they can be shipped, reworked
or written down deliberately instead of forgotten.
"""

from typing import Any

from meltmark.store import Store
from meltmark.units import as_of_date, parse_date

_BUCKETS = ((30, "0_30"), (60, "31_60"), (90, "61_90"), (180, "91_180"))


def _bucket(age_days: int) -> str:
    for limit, name in _BUCKETS:
        if age_days <= limit:
            return name
    return "over_180"


def stock_ageing(store: Store, as_of: str | None = None) -> dict[str, Any]:
    day = as_of_date(as_of)
    rows = store.rows(
        "SELECT s.code, s.part_number, s.revision, s.quantity, "
        "s.unit_cost_cents, s.received_on, b.code AS bin_code, "
        "l.code AS lot_code FROM finished_stock s "
        "JOIN warehouse_bins b ON b.id = s.bin_id "
        "LEFT JOIN lots l ON l.id = s.lot_id "
        "WHERE s.status = 'available' AND s.quantity > 0 "
        "ORDER BY s.received_on, s.code"
    )
    buckets: dict[str, dict[str, int]] = {}
    aged = []
    for row in rows:
        age = (day - parse_date(row["received_on"], "received on")).days
        value = int(row["quantity"]) * int(row["unit_cost_cents"])
        name = _bucket(age)
        entry = buckets.setdefault(name, {"lines": 0, "quantity": 0, "value_cents": 0})
        entry["lines"] += 1
        entry["quantity"] += int(row["quantity"])
        entry["value_cents"] += value
        aged.append({**row, "age_days": age, "value_cents": value, "bucket": name})
    slow = [row for row in aged if row["age_days"] > 90]
    return {
        "as_of": day.isoformat(),
        "buckets": buckets,
        "total_value_cents": sum(row["value_cents"] for row in aged),
        "slow_moving_value_cents": sum(row["value_cents"] for row in slow),
        "oldest": aged[:10],
        "slow_moving": slow,
    }
