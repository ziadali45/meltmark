"""Warranty-claim analytics: confirmation rate, cost per
confirmed unit, and failure modes repeating across heats.

A claim confirmed at a fraction of the claimed quantity
tells a different story from one confirmed in full, so
confirmation is read as a rate, not a count."""

from typing import Any

from meltmark import specs
from meltmark.store import Store
from meltmark.units import as_of_date, parse_date


def claim_rows(store: Store) -> list[dict[str, Any]]:
    """Every warranty claim with customer and dates."""
    rows = store.rows(
        "SELECT w.code, c.code AS customer_code, w.part_number, "
        "w.failure_mode, w.quantity_claimed, w.quantity_confirmed, "
        "w.claim_cost_cents, w.status, w.heat_code, w.reported_on, "
        "w.closed_on FROM warranty_claims w "
        "JOIN customers c ON c.id = w.customer_id ORDER BY w.reported_on, w.code"
    )
    for row in rows:
        row["reported_day"] = parse_date(str(row["reported_on"])[:10], "reported date")
        row["closed_day"] = (
            parse_date(str(row["closed_on"])[:10], "closed date") if row["closed_on"] else None
        )
    return rows


def failure_profiles(store: Store) -> list[dict[str, Any]]:
    """Claims, confirmation and cost per failure mode."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in claim_rows(store):
        grouped.setdefault(str(row["failure_mode"]), []).append(row)
    profiles: list[dict[str, Any]] = []
    for mode, rows in grouped.items():
        claimed = sum(int(row["quantity_claimed"]) for row in rows)
        confirmed = sum(int(row["quantity_confirmed"]) for row in rows)
        profiles.append(
            {
                "failure_mode": mode,
                "claims": len(rows),
                "claimed": claimed,
                "confirmed": confirmed,
                "confirmation_bp": confirmed * 10_000 // claimed if claimed else 0,
                "cost_cents": sum(int(row["claim_cost_cents"]) for row in rows),
                "heats": sorted({str(row["heat_code"]) for row in rows if row["heat_code"]}),
            }
        )
    profiles.sort(key=lambda p: (-int(p["cost_cents"]), str(p["failure_mode"])))
    return profiles


def customer_profiles(store: Store) -> list[dict[str, Any]]:
    """Claim profile per customer, costliest first."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in claim_rows(store):
        grouped.setdefault(str(row["customer_code"]), []).append(row)
    profiles: list[dict[str, Any]] = []
    for customer, rows in grouped.items():
        profiles.append(
            {
                "customer_code": customer,
                "claims": len(rows),
                "open": sum(1 for row in rows if row["status"] in ("open", "investigating")),
                "cost_cents": sum(int(row["claim_cost_cents"]) for row in rows),
                "parts": sorted({str(row["part_number"]) for row in rows}),
            }
        )
    profiles.sort(key=lambda p: (-int(p["cost_cents"]), str(p["customer_code"])))
    return profiles


def report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Warranty picture: open claims ageing, confirmation
    rate and cost per confirmed unit."""
    day = as_of_date(as_of)
    rows = claim_rows(store)
    open_rows = [row for row in rows if row["status"] in ("open", "investigating")]
    claimed = sum(int(row["quantity_claimed"]) for row in rows)
    confirmed = sum(int(row["quantity_confirmed"]) for row in rows)
    cost = sum(int(row["claim_cost_cents"]) for row in rows)
    return {
        "claims": len(rows),
        "by_status": {
            status: sum(1 for row in rows if row["status"] == status)
            for status in specs.WARRANTY_STATUSES
        },
        "open": len(open_rows),
        "oldest_open_days": (
            max((day - row["reported_day"]).days for row in open_rows) if open_rows else None
        ),
        "confirmation_bp": confirmed * 10_000 // claimed if claimed else 0,
        "cost_cents": cost,
        "cost_per_confirmed_cents": cost // confirmed if confirmed else None,
        "failure_modes": failure_profiles(store),
    }
