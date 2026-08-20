"""Supplier lead time: completion spans, on-time share,
variability and the safety stock it implies."""

from meltmark import lead_time
from meltmark.store import Store


def _supplier(store: Store, code: str) -> int:
    cursor = store.conn.execute(
        "INSERT INTO suppliers (code, name, created_at) VALUES (?, ?, '2026-01-01T08:00:00+00:00')",
        (code, code.title()),
    )
    store.conn.commit()
    return int(cursor.lastrowid or 0)


def _order(
    store: Store,
    code: str,
    supplier_id: int,
    ordered: str,
    expected: str,
    received: str | None,
    quantity_g: int = 100_000,
    received_g: int | None = None,
) -> None:
    cursor = store.conn.execute(
        "INSERT INTO purchase_orders (code, supplier_id, status, ordered_at, expected_at, "
        "created_at) VALUES (?, ?, 'received', ?, ?, ?)",
        (code, supplier_id, ordered, expected, ordered),
    )
    po_id = int(cursor.lastrowid or 0)
    landed = quantity_g if received_g is None else received_g
    cursor = store.conn.execute(
        "INSERT INTO po_lines (po_id, line_no, kind, quantity_g, received_g) "
        "VALUES (?, 1, 'pig_iron', ?, ?)",
        (po_id, quantity_g, landed),
    )
    line_id = int(cursor.lastrowid or 0)
    if received is not None:
        cursor = store.conn.execute(
            "INSERT INTO material_lots (code, kind, supplier, received_g, remaining_g, "
            "received_at, created_at) VALUES (?, 'pig_iron', 'seed', ?, ?, ?, ?)",
            (f"LOT-{code}", landed, landed, received, received),
        )
        lot_id = int(cursor.lastrowid or 0)
        store.conn.execute(
            "INSERT INTO goods_receipts (code, po_line_id, material_lot_id, mass_g, "
            "received_at, actor, created_at) VALUES (?, ?, ?, ?, ?, 'sam', ?)",
            (f"GR-{code}", line_id, lot_id, landed, received, received),
        )
    store.conn.commit()


def test_outcomes_lead_and_on_time(store: Store) -> None:
    supplier = _supplier(store, "IRONCO")
    _order(store, "PO-1", supplier, "2026-01-01", "2026-01-15", "2026-01-11")
    _order(store, "PO-2", supplier, "2026-02-01", "2026-02-15", "2026-02-21")
    _order(store, "PO-3", supplier, "2026-03-01", "2026-03-15", None, received_g=40_000)
    outcomes = {row["code"]: row for row in lead_time.order_outcomes(store)}
    assert outcomes["PO-1"]["lead_days"] == 10
    assert outcomes["PO-1"]["on_time"] is True
    assert outcomes["PO-2"]["lead_days"] == 20
    assert outcomes["PO-2"]["on_time"] is False
    assert outcomes["PO-3"]["complete"] is False
    assert outcomes["PO-3"]["fill_bp"] == 4000


def test_statistics_and_safety_stock() -> None:
    stats = lead_time.lead_statistics([10, 20])
    assert stats["mean_milli_days"] == 15_000
    assert stats["deviation_milli_days"] == 5000
    assert stats["variability_bp"] == 3333
    assert lead_time.lead_statistics([])["mean_milli_days"] is None
    # 100 kg/day, 5 days deviation, z 1.645 -> 822.5 kg buffer.
    assert lead_time.safety_stock_g(100_000, 5000) == 822_500


def test_report_profiles_and_late_orders(store: Store) -> None:
    iron = _supplier(store, "IRONCO")
    scrap = _supplier(store, "SCRAPCO")
    _order(store, "PO-1", iron, "2026-01-01", "2026-01-15", "2026-01-11")
    _order(store, "PO-2", iron, "2026-02-01", "2026-02-15", "2026-02-21")
    _order(store, "PO-3", scrap, "2026-01-01", "2026-01-20", "2026-01-06")
    report = lead_time.report(store, daily_demand_g=100_000)
    assert report["orders"] == 3
    assert report["on_time_bp"] == 6666
    assert report["late_orders"] == ["PO-2"]
    profiles = {row["supplier_code"]: row for row in report["suppliers"]}
    assert profiles["IRONCO"]["on_time_bp"] == 5000
    assert profiles["IRONCO"]["safety_stock_g"] == 822_500
    assert profiles["SCRAPCO"]["lead"]["mean_milli_days"] == 5000
