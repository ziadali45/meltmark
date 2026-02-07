"""Complaint response analytics: how quickly customer
complaints move from receipt to closure, which are ageing
past their response date, and where repeats cluster.

Severity sets the expectation: a critical complaint ageing
in containment is a different risk from a minor one waiting
on verification, so ageing is always read by severity."""

from typing import Any

from meltmark import specs
from meltmark.store import Store
from meltmark.units import as_of_date, parse_date

OPEN_STATUSES = tuple(status for status in specs.COMPLAINT_STATUSES if status != "closed")


def complaint_rows(store: Store) -> list[dict[str, Any]]:
    """Every complaint with parsed lifecycle dates."""
    rows = store.rows(
        "SELECT code, customer_code, part_number, lot_code, source, "
        "severity, quantity, received_on, response_due_on, status, "
        "owner, closed_on FROM customer_complaints "
        "ORDER BY received_on, code"
    )
    for row in rows:
        row["received_day"] = parse_date(str(row["received_on"])[:10], "received date")
        row["due_day"] = (
            parse_date(str(row["response_due_on"])[:10], "response due date")
            if row["response_due_on"]
            else None
        )
        row["closed_day"] = (
            parse_date(str(row["closed_on"])[:10], "closed date") if row["closed_on"] else None
        )
    return rows


def closure_days(rows: list[dict[str, Any]]) -> list[int]:
    """Days from receipt to closure for closed complaints."""
    return [
        (row["closed_day"] - row["received_day"]).days
        for row in rows
        if row["closed_day"] is not None
    ]


def severity_profiles(store: Store, as_of: str | None = None) -> list[dict[str, Any]]:
    """Open, overdue and closure profile per severity."""
    day = as_of_date(as_of)
    rows = complaint_rows(store)
    profiles = []
    for severity in specs.COMPLAINT_SEVERITIES:
        group = [row for row in rows if row["severity"] == severity]
        open_group = [row for row in group if row["status"] in OPEN_STATUSES]
        overdue = [row for row in open_group if row["due_day"] is not None and row["due_day"] < day]
        closed = closure_days(group)
        profiles.append(
            {
                "severity": severity,
                "complaints": len(group),
                "open": len(open_group),
                "overdue": len(overdue),
                "closed": len(closed),
                "mean_closure_days": sum(closed) // len(closed) if closed else None,
                "oldest_open_days": (
                    max((day - row["received_day"]).days for row in open_group)
                    if open_group
                    else None
                ),
            }
        )
    return profiles


def source_profiles(store: Store) -> list[dict[str, Any]]:
    """Complaint volume and affected quantity per source."""
    rows = complaint_rows(store)
    profiles: list[dict[str, Any]] = []
    for source in specs.COMPLAINT_SOURCES:
        group = [row for row in rows if row["source"] == source]
        profiles.append(
            {
                "source": source,
                "complaints": len(group),
                "open": sum(1 for row in group if row["status"] in OPEN_STATUSES),
                "quantity": sum(int(row["quantity"]) for row in group),
                "customers": sorted({str(row["customer_code"]) for row in group}),
            }
        )
    profiles.sort(key=lambda p: (-int(p["complaints"]), str(p["source"])))
    return profiles
