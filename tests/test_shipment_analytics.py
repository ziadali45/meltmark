"""Shipment analytics: packing share, carrier weight and
in-transit age over dispatched shipments."""

from meltmark import shipment_analytics
from meltmark.store import Store
from seed import raw_customer


def _seed(store: Store) -> None:
    raw_customer(store)
    store.conn.execute(
        "INSERT INTO lots (code, mold_id, order_id, quantity_good, created_at) "
        "VALUES ('LOT-1', 1, 1, 100, '2026-01-01T00:00:00+00:00')"
    )
    store.conn.execute(
        "INSERT INTO shipments (code, customer_id, status, carrier, "
        "dispatched_at, created_at) VALUES ('SHP-1', 1, 'dispatched', "
        "'RoadCo', '2026-01-10', '2026-01-10T00:00:00+00:00')"
    )
    store.conn.execute(
        "INSERT INTO shipment_lines (shipment_id, lot_id, order_id, quantity, "
        "unit_weight_g, packing_g) VALUES (1, 1, 1, 10, 5000, 5000)"
    )
    store.conn.commit()


def test_packing_share_and_transit(store: Store) -> None:
    _seed(store)
    report = shipment_analytics.report(store, as_of="2026-01-20")
    assert report["net_g"] == 50000
    assert report["packing_bp"] == 1000
    assert report["in_transit"] == ["SHP-1"]
    transit = shipment_analytics.in_transit(store, as_of="2026-01-20")
    assert transit[0]["days_in_transit"] == 10


def test_carrier_profile(store: Store) -> None:
    _seed(store)
    carriers = shipment_analytics.carrier_profiles(store)
    assert carriers[0]["carrier"] == "RoadCo"
    assert carriers[0]["gross_g"] == 55000
    customers = shipment_analytics.customer_profiles(store)
    assert customers[0]["packing_bp"] == 1000


def test_empty_shipments(store: Store) -> None:
    report = shipment_analytics.report(store, as_of="2026-01-20")
    assert report["shipments"] == 0
    assert report["in_transit"] == []
    assert report["packing_bp"] == 0
