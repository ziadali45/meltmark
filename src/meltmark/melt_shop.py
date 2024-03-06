"""Melt-shop scheduling report: furnace utilisation, unscheduled
planned heats, lining risk and alloy changeovers.

Utilisation is booked heat/pour minutes against the window length,
per furnace. A planned heat with no schedule entry is invisible to
the shop floor, so it is named. Changeovers count alloy switches in
each furnace's booked sequence — every switch is a wash heat or a
contamination risk, so the sequence is shown, not just the count.
"""

from datetime import datetime
from itertools import pairwise
from typing import Any

from meltmark.errors import ValidationError
from meltmark.store import Store
from meltmark.units import parse_moment


def _minutes(starts_at: str, ends_at: str) -> int:
    start = datetime.fromisoformat(starts_at)
    end = datetime.fromisoformat(ends_at)
    return int((end - start).total_seconds()) // 60


def melt_shop_report(store: Store, since: str, until: str) -> dict[str, Any]:
    """Furnace load and scheduling gaps between two moments."""
    parse_moment(since, "since")
    parse_moment(until, "until")
    window_minutes = _minutes(since, until)
    if window_minutes <= 0:
        raise ValidationError("until must be after since")
    entries = store.rows(
        "SELECT e.code, e.kind, e.asset_code, e.starts_at, e.ends_at, "
        "h.code AS heat_code, a.code AS alloy_code "
        "FROM schedule_entries e "
        "LEFT JOIN heats h ON h.id = e.heat_id "
        "LEFT JOIN alloys a ON a.id = h.alloy_id "
        "WHERE e.asset_kind = 'furnace' AND e.status = 'planned' "
        "AND e.ends_at > ? AND e.starts_at < ? "
        "ORDER BY e.asset_code, e.starts_at, e.code",
        (since, until),
    )
    furnaces = store.rows(
        "SELECT code, kind, status, capacity_g, lining_heats, lining_limit "
        "FROM furnaces ORDER BY code"
    )
    by_furnace: dict[str, list[dict[str, Any]]] = {}
    for entry in entries:
        by_furnace.setdefault(str(entry["asset_code"]), []).append(entry)
    furnace_rows = []
    for furnace in furnaces:
        booked = by_furnace.get(str(furnace["code"]), [])
        booked_minutes = sum(_minutes(e["starts_at"], e["ends_at"]) for e in booked)
        alloys = [str(e["alloy_code"]) for e in booked if e["alloy_code"]]
        changeovers = sum(1 for before, after in pairwise(alloys) if before != after)
        limit = furnace["lining_limit"]
        furnace_rows.append(
            {
                **furnace,
                "booked_entries": len(booked),
                "booked_minutes": booked_minutes,
                "utilisation_bp": booked_minutes * 10_000 // window_minutes,
                "alloy_sequence": alloys,
                "changeovers": changeovers,
                "lining_remaining_heats": (
                    int(limit) - int(furnace["lining_heats"]) if limit is not None else None
                ),
            }
        )
    unscheduled = store.rows(
        "SELECT h.code AS heat_code, f.code AS furnace_code, a.code AS alloy_code "
        "FROM heats h JOIN furnaces f ON f.id = h.furnace_id "
        "JOIN alloys a ON a.id = h.alloy_id "
        "WHERE h.status = 'planned' AND NOT EXISTS ("
        "SELECT 1 FROM schedule_entries e WHERE e.heat_id = h.id "
        "AND e.status = 'planned') ORDER BY h.code"
    )
    return {
        "since": since,
        "until": until,
        "window_minutes": window_minutes,
        "furnaces": furnace_rows,
        "idle_furnaces": [row["code"] for row in furnace_rows if not row["booked_entries"]],
        "unscheduled_planned_heats": unscheduled,
        "total_changeovers": sum(int(row["changeovers"]) for row in furnace_rows),
    }
