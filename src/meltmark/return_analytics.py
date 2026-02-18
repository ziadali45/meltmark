"""Customer-return analytics: disposition mix, short
receipts against authorised quantity, and returns still
waiting on inspection.

A return that arrives short or sits undispositioned ties
up credit and stock decisions, so both are named rather
than averaged away."""

from typing import Any

from meltmark import specs
from meltmark.store import Store
from meltmark.units import as_of_date, parse_date


def return_rows(store: Store) -> list[dict[str, Any]]:
    """Every return with line totals and lifecycle dates."""
    rows = store.rows(
        "SELECT r.id, r.code, r.status, r.reason_code, r.received_at, "
        "r.created_at, c.code AS customer_code FROM customer_returns r "
        "JOIN customers c ON c.id = r.customer_id ORDER BY r.code"
    )
    store.attach_children(rows, "return_lines", "return_id", "lines", "id")
    for row in rows:
        row["authorised_quantity"] = sum(int(line["quantity"]) for line in row["lines"])
        row["received_quantity"] = sum(int(line["received_quantity"] or 0) for line in row["lines"])
        row["pending_lines"] = sum(1 for line in row["lines"] if line["disposition"] == "pending")
        row["created_day"] = parse_date(str(row["created_at"])[:10], "created date")
    return rows


def disposition_mix(store: Store) -> list[dict[str, Any]]:
    """Returned quantity and share by line disposition."""
    rows = store.rows(
        "SELECT disposition, COALESCE(SUM(received_quantity), 0) AS quantity, "
        "COUNT(*) AS lines FROM return_lines GROUP BY disposition"
    )
    by_name = {str(row["disposition"]): row for row in rows}
    total = sum(int(row["quantity"]) for row in rows)
    mix: list[dict[str, Any]] = []
    for disposition in specs.RMA_DISPOSITIONS:
        row = by_name.get(disposition, {"quantity": 0, "lines": 0})
        quantity = int(row["quantity"])
        mix.append(
            {
                "disposition": disposition,
                "lines": int(row["lines"]),
                "quantity": quantity,
                "share_bp": quantity * 10_000 // total if total else 0,
            }
        )
    return mix


def reason_profiles(store: Store) -> list[dict[str, Any]]:
    """Return volume by reason code, largest first."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in return_rows(store):
        grouped.setdefault(str(row["reason_code"]), []).append(row)
    profiles: list[dict[str, Any]] = []
    for reason, rows in grouped.items():
        profiles.append(
            {
                "reason_code": reason,
                "returns": len(rows),
                "authorised_quantity": sum(int(r["authorised_quantity"]) for r in rows),
                "received_quantity": sum(int(r["received_quantity"]) for r in rows),
                "customers": sorted({str(r["customer_code"]) for r in rows}),
            }
        )
    profiles.sort(key=lambda p: (-int(p["returns"]), str(p["reason_code"])))
    return profiles


def report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Returns picture: short receipts, undispositioned
    lines and authorised returns ageing unreceived."""
    day = as_of_date(as_of)
    rows = return_rows(store)
    received = [row for row in rows if row["status"] in ("received", "inspected", "closed")]
    short = [
        row for row in received if int(row["received_quantity"]) < int(row["authorised_quantity"])
    ]
    awaiting = [row for row in rows if row["status"] == "authorised"]
    return {
        "returns": len(rows),
        "by_status": {
            status: sum(1 for row in rows if row["status"] == status)
            for status in specs.RMA_STATUSES
        },
        "short_receipts": [row["code"] for row in short],
        "short_quantity": sum(
            int(row["authorised_quantity"]) - int(row["received_quantity"]) for row in short
        ),
        "pending_disposition_lines": sum(int(row["pending_lines"]) for row in rows),
        "awaiting_receipt": [
            {"code": row["code"], "age_days": (day - row["created_day"]).days} for row in awaiting
        ],
        "dispositions": disposition_mix(store),
    }
