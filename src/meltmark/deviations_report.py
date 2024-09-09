"""Deviation ageing and expiry report."""

from typing import Any

from meltmark.store import Store
from meltmark.units import as_of_date, parse_date


def deviation_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Ageing requests, approved deviations near expiry or exhaustion,
    and expired-but-approved rows that must not be used."""
    day = as_of_date(as_of)
    rows = store.rows(
        "SELECT d.*, c.code AS customer_code FROM deviation_requests d "
        "JOIN customers c ON c.id = d.customer_id ORDER BY d.requested_on, d.code"
    )
    ageing = []
    expiring = []
    expired = []
    for row in rows:
        remaining = int(row["quantity_limit"]) - int(row["quantity_used"])
        if row["status"] == "requested":
            ageing.append(
                {
                    "code": row["code"],
                    "customer_code": row["customer_code"],
                    "age_days": (day - parse_date(row["requested_on"], "requested")).days,
                }
            )
        if row["status"] == "approved" and row["expires_on"]:
            expiry = parse_date(row["expires_on"], "expires on")
            if expiry < day:
                expired.append(row["code"])
            elif (expiry - day).days <= 14 or remaining * 10 <= int(row["quantity_limit"]):
                expiring.append(
                    {
                        "code": row["code"],
                        "expires_on": row["expires_on"],
                        "quantity_remaining": remaining,
                    }
                )
    return {
        "as_of": day.isoformat(),
        "total": len(rows),
        "ageing_requests": ageing,
        "expiring_or_exhausting": expiring,
        "expired_still_approved": expired,
    }
