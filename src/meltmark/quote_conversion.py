"""Quotation conversion: sent quotes against accepted orders.

Win rate by customer and quoted value won versus lost shows
where estimating effort pays, and which customers quote-shop.
Expired sent quotes count as lost once past validity.
"""

from typing import Any

from meltmark.store import Store
from meltmark.units import as_of_date, parse_date


def quote_conversion(store: Store, as_of: str | None = None) -> dict[str, Any]:
    conversion_day = as_of_date(as_of)
    rows = store.rows(
        "SELECT q.code, q.status, q.valid_until, c.code AS customer_code, "
        "COALESCE(SUM(ql.quantity * ql.unit_price_cents "
        "+ ql.tooling_charge_cents), 0) AS value_cents "
        "FROM quotations q "
        "JOIN customers c ON c.id = q.customer_id "
        "LEFT JOIN quote_lines ql ON ql.quote_id = q.id "
        "GROUP BY q.code, q.status, q.valid_until, c.code "
        "ORDER BY c.code, q.code"
    )
    customers: dict[str, dict[str, Any]] = {}
    for row in rows:
        entry = customers.setdefault(
            str(row["customer_code"]),
            {
                "customer_code": row["customer_code"],
                "sent": 0,
                "accepted": 0,
                "rejected": 0,
                "expired": 0,
                "open": 0,
                "won_value_cents": 0,
                "lost_value_cents": 0,
            },
        )
        status = str(row["status"])
        value = int(row["value_cents"])
        if status in ("draft", "cancelled"):
            continue
        entry["sent"] += 1
        if status == "accepted":
            entry["accepted"] += 1
            entry["won_value_cents"] += value
        elif status == "rejected":
            entry["rejected"] += 1
            entry["lost_value_cents"] += value
        elif status == "expired" or (
            parse_date(str(row["valid_until"]), "valid until") < conversion_day
        ):
            entry["expired"] += 1
            entry["lost_value_cents"] += value
        else:
            entry["open"] += 1
    ranked = []
    for entry in customers.values():
        decided = entry["accepted"] + entry["rejected"] + entry["expired"]
        entry["win_rate_bp"] = entry["accepted"] * 10_000 // decided if decided else None
        ranked.append(entry)
    ranked.sort(key=lambda entry: (entry["win_rate_bp"] is None, entry["win_rate_bp"]))
    return {"as_of": conversion_day.isoformat(), "customers": ranked}
