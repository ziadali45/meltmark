"""Return analytics: disposition mix, short receipts and
returns awaiting receipt or disposition."""

from meltmark import return_analytics
from meltmark.store import Store


def _seed(store: Store) -> None:
    store.conn.execute("PRAGMA foreign_keys = OFF")
    store.conn.execute(
        "INSERT INTO customers (code, name, created_at) "
        "VALUES ('CUST-1', 'Acme', '2026-01-01T00:00:00+00:00')"
    )
    store.conn.execute(
        "INSERT INTO shipments (code, customer_id, status, created_at) "
        "VALUES ('SHP-1', 1, 'delivered', '2026-01-01T00:00:00+00:00')"
    )
    store.conn.execute(
        "INSERT INTO lots (code, mold_id, order_id, quantity_good, created_at) "
        "VALUES ('LOT-1', 1, 1, 100, '2026-01-01T00:00:00+00:00')"
    )
    store.conn.execute(
        "INSERT INTO shipment_lines (shipment_id, lot_id, order_id, quantity, "
        "unit_weight_g) VALUES (1, 1, 1, 100, 500)"
    )
    store.conn.execute(
        "INSERT INTO customer_returns (code, customer_id, shipment_id, status, "
        "reason_code, actor, created_at) VALUES "
        "('RMA-1', 1, 1, 'received', 'porosity', 'test', '2026-01-10T00:00:00+00:00')"
    )
    store.conn.execute(
        "INSERT INTO return_lines (return_id, shipment_line_id, quantity, "
        "received_quantity, disposition) VALUES (1, 1, 10, 7, 'scrap')"
    )
    store.conn.commit()


def test_short_receipt_and_mix(store: Store) -> None:
    _seed(store)
    report = return_analytics.report(store, as_of="2026-01-31")
    assert report["returns"] == 1
    assert report["short_receipts"] == ["RMA-1"]
    assert report["short_quantity"] == 3
    mix = {entry["disposition"]: entry for entry in report["dispositions"]}
    assert mix["scrap"]["quantity"] == 7
    assert mix["scrap"]["share_bp"] == 10_000


def test_reason_profiles(store: Store) -> None:
    _seed(store)
    profiles = return_analytics.reason_profiles(store)
    assert profiles[0]["reason_code"] == "porosity"
    assert profiles[0]["customers"] == ["CUST-1"]
    assert profiles[0]["received_quantity"] == 7
