"""Tooling locations: where every pattern and core box actually is.

Movements are append-only; the current location is the latest
movement. A tool with no recorded location, or one that has not
moved in a year while supposedly in service, is named in the
report instead of being discovered missing at moulding time.
"""

from typing import Any

from meltmark import tooling
from meltmark.store import Store, utc_now
from meltmark.units import as_of_date, clean_code, clean_text, date_or_today, parse_date


def move_tooling(
    store: Store,
    actor: str | None,
    code: str,
    tooling_code: str,
    location: str,
    reason: str = "",
    moved_on: str | None = None,
) -> dict[str, Any]:
    code = clean_code(code, "movement code")
    with store.audited(actor, "move", "tooling_location", code) as entry:
        tool = tooling.get_tooling(store, tooling_code)
        entry.detail = f"{tool['code']} -> {location.strip()}"
        store.insert_unique(
            "INSERT INTO tooling_locations (code, tooling_id, location, "
            "reason, moved_on, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                tool["id"],
                clean_text(location, "location"),
                reason.strip(),
                date_or_today(moved_on, "moved on"),
                entry.actor,
                utc_now(),
            ),
            "tooling location",
            code,
        )
    return current_location(store, tooling_code)


def current_location(store: Store, tooling_code: str) -> dict[str, Any]:
    tool = tooling.get_tooling(store, tooling_code)
    history = store.rows(
        "SELECT code, location, reason, moved_on, actor FROM tooling_locations "
        "WHERE tooling_id = ? ORDER BY moved_on, code",
        (tool["id"],),
    )
    return {
        "tooling_code": tool["code"],
        "kind": tool["kind"],
        "status": tool["status"],
        "current_location": history[-1]["location"] if history else None,
        "movements": len(history),
        "history": history,
    }


def location_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Current location per tool, unlocated tools, stale locations."""
    day = as_of_date(as_of)
    rows = store.rows(
        "SELECT t.code AS tooling_code, t.kind, t.status, "
        "(SELECT l.location FROM tooling_locations l WHERE l.tooling_id = t.id "
        "ORDER BY l.moved_on DESC, l.code DESC LIMIT 1) AS location, "
        "(SELECT MAX(l.moved_on) FROM tooling_locations l "
        "WHERE l.tooling_id = t.id) AS last_moved_on, "
        "(SELECT COUNT(*) FROM tooling_locations l WHERE l.tooling_id = t.id) "
        "AS movements FROM tooling t ORDER BY t.code"
    )
    unlocated = []
    stale = []
    for row in rows:
        if row["location"] is None:
            if row["status"] != "retired":
                unlocated.append(row["tooling_code"])
        elif row["status"] == "available" and row["last_moved_on"]:
            age = (day - parse_date(row["last_moved_on"], "moved on")).days
            row["days_at_location"] = age
            if age > 365:
                stale.append(row["tooling_code"])
    by_location: dict[str, int] = {}
    for row in rows:
        if row["location"]:
            by_location[str(row["location"])] = by_location.get(str(row["location"]), 0) + 1
    return {
        "as_of": day.isoformat(),
        "tools": rows,
        "by_location": by_location,
        "unlocated_active_tools": unlocated,
        "stale_locations": stale,
    }
