"""Supplier claim recovery report."""

from typing import Any

from meltmark.store import Store
from meltmark.supplier_claims import list_claims
from meltmark.units import as_of_date, parse_date


def claim_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Outstanding claimed value, ageing of open claims, and the
    recovery rate on settled claims by supplier."""
    day = as_of_date(as_of)
    rows = list_claims(store)
    settled = [row for row in rows if row["status"] == "settled"]
    claimed_settled = sum(int(row["claimed_cents"]) for row in settled)
    recovered = sum(int(row["recovered_cents"] or 0) for row in settled)
    outstanding = [row for row in rows if row["status"] in ("draft", "submitted", "accepted")]
    ageing = [
        {
            "code": row["code"],
            "supplier_code": row["supplier_code"],
            "status": row["status"],
            "claimed_cents": row["claimed_cents"],
            "age_days": (day - parse_date(row["opened_on"], "opened on")).days,
        }
        for row in outstanding
    ]
    by_supplier: dict[str, dict[str, int]] = {}
    for row in settled:
        bucket = by_supplier.setdefault(
            str(row["supplier_code"]), {"claimed_cents": 0, "recovered_cents": 0}
        )
        bucket["claimed_cents"] += int(row["claimed_cents"])
        bucket["recovered_cents"] += int(row["recovered_cents"] or 0)
    return {
        "as_of": day.isoformat(),
        "total": len(rows),
        "outstanding_cents": sum(int(row["claimed_cents"]) for row in outstanding),
        "outstanding": ageing,
        "settled_claimed_cents": claimed_settled,
        "settled_recovered_cents": recovered,
        "recovery_rate_bp": (recovered * 10_000 // claimed_settled if claimed_settled else None),
        "by_supplier": by_supplier,
    }
