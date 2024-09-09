"""Work-in-progress lot ageing: castings stuck in route.

Lots still in route are bucketed by days since shakeout so the
shop floor sees where castings wait: fresh, ageing, stale, and
the oldest lots named individually for expediting.
"""

from typing import Any

from meltmark.store import Rows, Store
from meltmark.units import as_of_date, parse_date

_BUCKETS = (
    ("0-3 days", 3),
    ("4-7 days", 7),
    ("8-14 days", 14),
    ("15-30 days", 30),
    ("over 30 days", None),
)


def _bucket(age_days: int) -> str:
    for label, limit in _BUCKETS:
        if limit is None or age_days <= limit:
            return label
    return _BUCKETS[-1][0]


def wip_ageing(store: Store, as_of: str | None = None) -> dict[str, Any]:
    report_day = as_of_date(as_of)
    rows = store.rows(
        "SELECT l.code, l.quantity_good, l.created_at, "
        "o.part_number, o.code AS order_code, a.code AS alloy_code "
        "FROM lots l JOIN orders o ON o.id = l.order_id "
        "JOIN alloys a ON a.id = o.alloy_id "
        "WHERE l.status = 'in_route' ORDER BY l.created_at, l.code"
    )
    buckets: dict[str, dict[str, Any]] = {
        label: {"bucket": label, "lots": 0, "castings": 0} for label, _ in _BUCKETS
    }
    aged: Rows = []
    for row in rows:
        created = parse_date(str(row["created_at"])[:10], "lot created at")
        age_days = (report_day - created).days
        entry = buckets[_bucket(age_days)]
        entry["lots"] += 1
        entry["castings"] += int(row["quantity_good"])
        aged.append({**row, "age_days": age_days})
    aged.sort(key=lambda row: -int(row["age_days"]))
    return {
        "as_of": report_day.isoformat(),
        "wip_lots": len(rows),
        "buckets": list(buckets.values()),
        "oldest": aged[:20],
    }
