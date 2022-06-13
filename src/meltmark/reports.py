"""Aggregation reports. Arithmetic happens in SQL, not by loading tables
into Python."""

import json
from typing import Any

from meltmark.store import Store


def summary(store: Store) -> dict[str, Any]:
    counts = store.one(
        "SELECT (SELECT COUNT(*) FROM alloys) AS alloys, "
        "(SELECT COUNT(*) FROM customers) AS customers, "
        "(SELECT COUNT(*) FROM tooling) AS tooling, "
        "(SELECT COUNT(*) FROM furnaces) AS furnaces, "
        "(SELECT COUNT(*) FROM orders) AS orders, "
        "(SELECT COUNT(*) FROM heats) AS heats"
    )
    assert counts is not None
    orders_by_status = store.rows(
        "SELECT status, COUNT(*) AS orders, "
        "COALESCE(SUM(quantity * unit_price_cents), 0) AS value_cents, "
        "COALESCE(SUM(quantity * casting_weight_g), 0) AS casting_g "
        "FROM orders GROUP BY status ORDER BY status"
    )
    open_value = store.one(
        "SELECT COALESCE(SUM(quantity * unit_price_cents), 0) AS v FROM orders "
        "WHERE status IN (SELECT value FROM json_each(?))",
        (json.dumps(["confirmed", "in_production"]),),
    )
    assert open_value is not None
    yield_by_alloy = store.rows(
        "SELECT a.code AS alloy_code, COUNT(h.id) AS poured_heats, "
        "COALESCE(SUM(c.mass_g), 0) AS charge_g, "
        "COALESCE(SUM(h.good_g), 0) AS good_g, "
        "COALESCE(SUM(h.returns_g), 0) AS returns_g "
        "FROM heats h JOIN alloys a ON a.id = h.alloy_id "
        "LEFT JOIN (SELECT heat_id, SUM(mass_g) AS mass_g FROM charge_lines "
        "           GROUP BY heat_id) c ON c.heat_id = h.id "
        "WHERE h.status = 'poured' GROUP BY a.code ORDER BY a.code"
    )
    for row in yield_by_alloy:
        row["yield_bp"] = row["good_g"] * 10_000 // row["charge_g"] if row["charge_g"] else None
        row["loss_g"] = row["charge_g"] - row["good_g"] - row["returns_g"]
    furnace_use = store.rows(
        "SELECT f.code AS furnace_code, f.status, f.lining_heats, f.lining_limit, "
        "COUNT(h.id) AS heats FROM furnaces f "
        "LEFT JOIN heats h ON h.furnace_id = f.id GROUP BY f.id ORDER BY f.code"
    )
    return {
        "counts": counts,
        "orders_by_status": orders_by_status,
        "open_order_value_cents": int(open_value["v"]),
        "yield_by_alloy": yield_by_alloy,
        "furnaces": furnace_use,
    }
