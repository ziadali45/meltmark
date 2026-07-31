"""Customer on-time delivery: castings shipped against order
due dates, late lines named worst first."""

from meltmark import on_time_delivery
from meltmark.store import Store
from seed import raw_customer


def _shipment(
    store: Store,
    code: str,
    customer_id: int,
    order_id: int,
    dispatched_at: str,
    quantity: int,
) -> None:
    shipment_id = store.conn.execute(
        "INSERT INTO shipments (code, customer_id, status, dispatched_at, "
        "created_at) VALUES (?, ?, 'dispatched', ?, "
        "'2026-01-01T00:00:00+00:00')",
        (code, customer_id, dispatched_at),
    ).lastrowid
    store.conn.execute(
        "INSERT INTO shipment_lines (shipment_id, lot_id, order_id, "
        "quantity, unit_weight_g) VALUES (?, ?, ?, ?, 5000)",
        (shipment_id, shipment_id, order_id, quantity),
    )


def _seed(store: Store) -> None:
    raw_customer(store)
    store.conn.execute(
        "INSERT INTO customers (code, name, created_at) "
        "VALUES ('CUST-2', 'Beta', '2026-01-01T00:00:00+00:00')"
    )
    for code, customer_id, due in (
        ("ORD-1", 1, "2027-01-10"),
        ("ORD-2", 1, "2027-01-10"),
        ("ORD-3", 2, "2027-01-12"),
    ):
        store.conn.execute(
            "INSERT INTO orders (code, customer_id, alloy_id, part_number, "
            "quantity, casting_weight_g, unit_price_cents, due_date, "
            "status, created_at) VALUES (?, ?, 1, 'P-1', 100, 5000, 1000, "
            "?, 'confirmed', '2026-01-01T00:00:00+00:00')",
            (code, customer_id, due),
        )
    _shipment(store, "SHP-1", 1, 1, "2027-01-09", 30)
    _shipment(store, "SHP-2", 1, 2, "2027-01-15", 10)
    _shipment(store, "SHP-3", 2, 3, "2027-01-20", 20)
    store.conn.commit()


def test_on_time_by_customer(store: Store) -> None:
    _seed(store)
    report = on_time_delivery.on_time_delivery(store)
    beta, acme = report["customers"]
    assert beta["customer_code"] == "CUST-2"
    assert beta["castings"] == 20
    assert beta["late_castings"] == 20
    assert beta["worst_days_late"] == 8
    assert beta["on_time_bp"] == 0
    assert acme["customer_code"] == "CUST-1"
    assert acme["lines"] == 2
    assert acme["castings"] == 40
    assert acme["on_time_castings"] == 30
    assert acme["late_castings"] == 10
    assert acme["worst_days_late"] == 5
    assert acme["on_time_bp"] == 7500
    assert [line["shipment_code"] for line in report["late_lines"]] == [
        "SHP-3",
        "SHP-2",
    ]
    assert report["late_lines"][0]["days_late"] == 8


def test_empty_store(store: Store) -> None:
    report = on_time_delivery.on_time_delivery(store)
    assert report["customers"] == []
    assert report["late_lines"] == []
