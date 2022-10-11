from meltmark import fulfilment, orders, shipments
from meltmark.store import Store
from seed import ACTOR, seed_accepted_lot


def test_fulfilment_counts_each_stage(store: Store) -> None:
    seed_accepted_lot(store)  # ORD-1: 40 ordered, lot of 4 accepted
    shipments.create_shipment(store, ACTOR, "SH-1", "ACME")
    shipments.add_shipment_line(store, ACTOR, "SH-1", "LOT-1", 3)
    report = fulfilment.fulfilment_report(store, as_of="2027-01-15")
    (row,) = report["orders"]
    assert row["ordered"] == 40
    assert row["produced"] == 4
    assert row["scrapped"] == 0
    assert row["accepted"] == 4
    assert row["shipped"] == 3
    assert row["outstanding"] == 37
    assert row["ready_unshipped"] == 1
    assert row["fulfilled_bp"] == 750


def test_backorders_exclude_draft_and_completed(store: Store) -> None:
    seed_accepted_lot(store)
    orders.create_order(store, ACTOR, "ORD-2", "ACME", "GJL250", "PH-200", 5, 1_000, 500)
    backorders = fulfilment.backorder_report(store, as_of="2027-01-15")
    assert [row["order_code"] for row in backorders["backorders"]] == ["ORD-1"]
    assert backorders["castings_owed"] == 40
    orders.transition(store, ACTOR, "ORD-1", "in_production")
    orders.transition(store, ACTOR, "ORD-1", "completed")
    assert fulfilment.backorder_report(store, as_of="2027-01-15")["orders_owed"] == 0
