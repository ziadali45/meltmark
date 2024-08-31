"""Nonconformance ageing and closure performance.

Open NCRs bucketed by age and severity, plus mean days to close
by disposition, so quality escapes do not sit undecided while
lots wait in quarantine.
"""

from typing import Any

from meltmark.store import Rows, Store
from meltmark.units import as_of_date, parse_date


def ncr_ageing(store: Store, as_of: str | None = None) -> dict[str, Any]:
    ageing_day = as_of_date(as_of)
    open_rows = store.rows(
        "SELECT code, reason_code, severity, created_at, "
        "(SELECT code FROM lots WHERE lots.id = nonconformances.lot_id) "
        "AS lot_code FROM nonconformances WHERE status = 'open' "
        "ORDER BY created_at, code"
    )
    buckets = {"0-7 days": 0, "8-30 days": 0, "31-90 days": 0, "over 90 days": 0}
    by_severity: dict[str, int] = {}
    aged: Rows = []
    for row in open_rows:
        created = parse_date(str(row["created_at"])[:10], "ncr created at")
        age = (ageing_day - created).days
        if age <= 7:
            buckets["0-7 days"] += 1
        elif age <= 30:
            buckets["8-30 days"] += 1
        elif age <= 90:
            buckets["31-90 days"] += 1
        else:
            buckets["over 90 days"] += 1
        severity = str(row["severity"])
        by_severity[severity] = by_severity.get(severity, 0) + 1
        aged.append({**row, "age_days": age})
    aged.sort(key=lambda row: -int(row["age_days"]))
    closed = store.rows(
        "SELECT disposition, COUNT(*) AS closed, "
        "AVG(julianday(closed_at) - julianday(created_at)) AS mean_days "
        "FROM nonconformances WHERE status = 'closed' "
        "AND closed_at IS NOT NULL GROUP BY disposition ORDER BY disposition"
    )
    return {
        "as_of": ageing_day.isoformat(),
        "open": len(open_rows),
        "buckets": buckets,
        "open_by_severity": by_severity,
        "oldest_open": aged[:20],
        "closure_by_disposition": closed,
    }
