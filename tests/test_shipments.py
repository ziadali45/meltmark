import pytest

from meltmark import customers, nonconformances, shipments
from meltmark.errors import ConflictError, TransitionError
from meltmark.store import Store
from seed import ACTOR, complete_route, seed_accepted_lot, seed_lot


def test_shipment_weights_and_dispatch(store: Store) -> None:
    seed_accepted_lot(store)
    shipments.create_shipment(store, ACTOR, "SH-1", "ACME", carrier="Road Co", reference="REF-9")
    shipment = shipments.add_shipment_line(store, ACTOR, "SH-1", "LOT-1", 3, packing_g=2_000)
    assert shipment["quantity"] == 3
    assert shipment["castings_g"] == 3 * 12_500
    assert shipment["gross_g"] == 39_500
    assert shipment["value_cents"] == 3 * 4_599
    shipments.create_shipment(store, ACTOR, "SH-2", "ACME")
    with pytest.raises(ConflictError, match="1 shippable"):
        shipments.add_shipment_line(store, ACTOR, "SH-2", "LOT-1", 2)
    dispatched = shipments.dispatch_shipment(store, ACTOR, "SH-1", at="2026-12-27T08:00:00+00:00")
    assert dispatched["status"] == "dispatched"
    assert dispatched["dispatched_at"] == "2026-12-27T08:00:00+00:00"
    with pytest.raises(TransitionError, match="dispatched -> cancelled"):
        shipments.cancel_shipment(store, ACTOR, "SH-1")
    delivered = shipments.deliver_shipment(store, ACTOR, "SH-1", at="2026-12-28T08:00:00+00:00")
    assert delivered["status"] == "delivered"
    listed = shipments.list_shipments(store, customer_code="ACME")
    assert [(row["code"], row["gross_g"]) for row in listed] == [("SH-1", 39_500), ("SH-2", 0)]


def test_only_qc_accepted_ships(store: Store) -> None:
    seed_lot(store)
    shipments.create_shipment(store, ACTOR, "SH-1", "ACME")
    with pytest.raises(ConflictError, match="route not complete"):
        shipments.add_shipment_line(store, ACTOR, "SH-1", "LOT-1", 1)
    complete_route(store, minutes=30)
    with pytest.raises(ConflictError, match="not QC-accepted"):
        shipments.add_shipment_line(store, ACTOR, "SH-1", "LOT-1", 1)
    with pytest.raises(ConflictError, match="no lines to dispatch"):
        shipments.dispatch_shipment(store, ACTOR, "SH-1")
    assert shipments.cancel_shipment(store, ACTOR, "SH-1")["status"] == "cancelled"


def test_open_ncr_and_wrong_customer_block_shipping(store: Store) -> None:
    seed_accepted_lot(store)
    customers.create_customer(store, ACTOR, "OTHER", "Other Castings")
    shipments.create_shipment(store, ACTOR, "SH-9", "OTHER")
    with pytest.raises(ConflictError, match="belongs to ACME"):
        shipments.add_shipment_line(store, ACTOR, "SH-9", "LOT-1", 1)
    nonconformances.raise_ncr(store, ACTOR, "NCR-9", "LOT-1", "surface", "minor", "rough finish")
    shipments.create_shipment(store, ACTOR, "SH-1", "ACME")
    with pytest.raises(ConflictError, match="not QC-accepted"):
        shipments.add_shipment_line(store, ACTOR, "SH-1", "LOT-1", 1)
    nonconformances.close_ncr(store, ACTOR, "NCR-9", "use_as_is", "within customer tolerance")
    shipment = shipments.add_shipment_line(store, ACTOR, "SH-1", "LOT-1", 4)
    assert shipment["quantity"] == 4


def test_cancelled_shipment_frees_its_castings(store: Store) -> None:
    seed_accepted_lot(store)
    shipments.create_shipment(store, ACTOR, "SH-1", "ACME")
    shipments.add_shipment_line(store, ACTOR, "SH-1", "LOT-1", 4)
    shipments.cancel_shipment(store, ACTOR, "SH-1")
    shipments.create_shipment(store, ACTOR, "SH-2", "ACME")
    replacement = shipments.add_shipment_line(store, ACTOR, "SH-2", "LOT-1", 4)
    assert replacement["value_cents"] == 4 * 4_599
    assert shipments.shippable_quantity(store, replacement["lines"][0]["lot_id"]) == 0
