"""Maintenance backlog analytics: open work orders aged
against their due dates, so overdue preventive work is
visible before it becomes the next breakdown.

Backlog health is read three ways: how old the open work
is, how far past due it has slipped, and whether completed
work is keeping pace with work arriving. A backlog that
grows while its oldest items age is a plant borrowing
reliability from next month."""

from typing import Any

from meltmark import specs
from meltmark.store import Store
from meltmark.units import as_of_date, parse_date

OPEN_STATUSES = ("open", "in_progress")


def work_order_rows(store: Store) -> list[dict[str, Any]]:
    """Every work order with parsed lifecycle dates."""
    rows = store.rows(
        "SELECT code, asset_kind, asset_code, kind, title, status, "
        "due_at, started_at, completed_at, downtime_minutes, created_at "
        "FROM work_orders ORDER BY created_at, code"
    )
    for row in rows:
        row["created_day"] = parse_date(str(row["created_at"])[:10], "created date")
        row["due_day"] = parse_date(str(row["due_at"])[:10], "due date") if row["due_at"] else None
        row["completed_day"] = (
            parse_date(str(row["completed_at"])[:10], "completed date")
            if row["completed_at"]
            else None
        )
    return rows


def age_band(age_days: int) -> str:
    """Ageing band for open work."""
    if age_days <= 7:
        return "up_to_week"
    if age_days <= 30:
        return "week_to_month"
    if age_days <= 90:
        return "month_to_quarter"
    return "over_quarter"


AGE_BANDS = ("up_to_week", "week_to_month", "month_to_quarter", "over_quarter")


def open_orders(rows: list[dict[str, Any]], as_of: Any) -> list[dict[str, Any]]:
    """Open and in-progress orders with age and overdue days
    measured at the as-of date, oldest first."""
    open_rows = []
    for row in rows:
        if row["status"] not in OPEN_STATUSES:
            continue
        age = (as_of - row["created_day"]).days
        overdue = (as_of - row["due_day"]).days if row["due_day"] else None
        open_rows.append(
            {
                "code": row["code"],
                "asset_kind": row["asset_kind"],
                "asset_code": row["asset_code"],
                "kind": row["kind"],
                "status": row["status"],
                "age_days": age,
                "age_band": age_band(age),
                "overdue_days": overdue if overdue is not None and overdue > 0 else 0,
                "due_at": row["due_at"],
            }
        )
    open_rows.sort(key=lambda entry: (-int(entry["age_days"]), str(entry["code"])))
    return open_rows


def kind_profiles(store: Store, as_of: str | None = None) -> list[dict[str, Any]]:
    """Backlog profile per work-order kind."""
    day = as_of_date(as_of)
    rows = work_order_rows(store)
    open_rows = open_orders(rows, day)
    profiles = []
    for kind in specs.WORK_ORDER_KINDS:
        group = [row for row in rows if row["kind"] == kind]
        open_group = [entry for entry in open_rows if entry["kind"] == kind]
        completed = [row for row in group if row["status"] == "completed"]
        profiles.append(
            {
                "kind": kind,
                "orders": len(group),
                "open": len(open_group),
                "overdue": sum(1 for e in open_group if int(e["overdue_days"]) > 0),
                "completed": len(completed),
                "oldest_open_days": (
                    max(int(e["age_days"]) for e in open_group) if open_group else None
                ),
            }
        )
    return profiles
