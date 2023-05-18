"""Recall scope: lot, heat and material-lot forward trace with
quantity reconciliation across shipments and finished stock."""

import pytest

from meltmark import recall, shipments, warehouse
from meltmark.errors import NotFoundError
from meltmark.store import Store
from seed import ACTOR, seed_accepted_lot


def test_recall_scope_reconciles(store: Store) -> None:
    seed_accepted_lot(store)
    shipments.create_shipment(store, ACTOR, "SH-1", "ACME")
    shipments.add_shipment_line(store, ACTOR, "SH-1", "LOT-1", 3)
    shipments.dispatch_shipment(store, ACTOR, "SH-1")
    warehouse.create_bin(store, ACTOR, "BIN-A1", capacity_units=100)
    warehouse.putaway(store, ACTOR, "STK-1", "PH-100", 1, "BIN-A1", lot_code="LOT-1")
    scope = recall.recall_scope(store, "lot", "LOT-1")
    assert scope["reconciliation"]["quantity_made"] == 4
    assert scope["reconciliation"]["quantity_shipped"] == 3
    assert scope["reconciliation"]["quantity_stocked"] == 1
    assert scope["reconciliation"]["quantity_unaccounted"] == 0
    assert scope["reconciliation"]["affected_customers"] == ["ACME"]
    heat_scope = recall.recall_scope(store, "heat", "H-1")
    assert heat_scope["lots"][0]["code"] == "LOT-1"
    with pytest.raises(NotFoundError):
        recall.recall_scope(store, "lot", "NOPE")
