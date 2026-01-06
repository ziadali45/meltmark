"""Transit analytics: carrier and customer profiles,
percentiles and overdue dispatched loads."""

from meltmark import transit
from meltmark.store import Store


def _customer(store: Store, code: str) -> int:
    cursor = store.conn.execute(
        "INSERT INTO customers (code, name, created_at) VALUES (?, ?, '2026-01-01T00:00:00+00:00')",
        (code, code),
    )
    store.conn.commit()
    return int(cursor.lastrowid or 0)


def _shipment(
    store: Store,
    code: str,
    customer_id: int,
    carrier: str,
    dispatched: str,
    delivered: str | None,
) -> None:
    store.conn.execute(
        "INSERT INTO shipments (code, customer_id, status, carrier, "
        "dispatched_at, delivered_at, created_at) VALUES "
        "(?, ?, ?, ?, ?, ?, '2026-01-01T00:00:00+00:00')",
        (
            code,
            customer_id,
            "delivered" if delivered else "dispatched",
            carrier,
            dispatched,
            delivered,
        ),
    )
    store.conn.commit()


def test_percentile_nearest_rank() -> None:
    assert transit.percentile_days([], 50) is None
    assert transit.percentile_days([5], 90) == 5
    assert transit.percentile_days([1, 2, 3, 4, 10], 50) == 3
    assert transit.percentile_days([1, 2, 3, 4, 10], 90) == 10


def test_carrier_and_customer_profiles(store: Store) -> None:
    customer = _customer(store, "CUST-1")
    _shipment(store, "SH-1", customer, "FastHaul", "2026-01-01", "2026-01-03")
    _shipment(store, "SH-2", customer, "FastHaul", "2026-01-05", "2026-01-09")
    _shipment(store, "SH-3", customer, "SlowRoad", "2026-01-02", "2026-01-12")
    _shipment(store, "SH-4", customer, "FastHaul", "2026-01-20", None)
    carriers = {p["carrier"]: p for p in transit.carrier_profiles(store)}
    assert carriers["FastHaul"]["shipments"] == 3
    assert carriers["FastHaul"]["in_transit"] == 1
    assert carriers["FastHaul"]["median_transit_days"] == 2
    assert carriers["SlowRoad"]["slowest_days"] == 10
    customers = transit.customer_profiles(store)
    assert customers[0]["customer_code"] == "CUST-1"
    assert customers[0]["carriers_used"] == ["FastHaul", "SlowRoad"]


def test_overdue_uses_carrier_p90(store: Store) -> None:
    customer = _customer(store, "CUST-1")
    _shipment(store, "SH-1", customer, "FastHaul", "2026-01-01", "2026-01-03")
    _shipment(store, "SH-2", customer, "FastHaul", "2026-01-10", None)
    _shipment(store, "SH-3", customer, "NewLane", "2026-01-25", None)
    overdue = transit.overdue_shipments(store, as_of="2026-01-31")
    assert [entry["code"] for entry in overdue] == ["SH-2"]
    assert overdue[0]["allowance_days"] == 4
    assert overdue[0]["days_over"] == 17


def test_report_summary(store: Store) -> None:
    customer = _customer(store, "CUST-1")
    _shipment(store, "SH-1", customer, "FastHaul", "2026-01-01", "2026-01-03")
    _shipment(store, "SH-2", customer, "SlowRoad", "2026-01-01", "2026-01-11")
    report = transit.report(store, as_of="2026-01-31")
    assert report["shipments"] == 2
    assert report["delivered"] == 2
    assert report["in_transit"] == 0
    assert report["slowest_carrier"] == "SlowRoad"
    assert report["overdue_codes"] == []
