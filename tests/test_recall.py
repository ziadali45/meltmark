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


def test_drill_passes_when_fully_accounted(store: Store) -> None:
    seed_accepted_lot(store)
    shipments.create_shipment(store, ACTOR, "SH-1", "ACME")
    shipments.add_shipment_line(store, ACTOR, "SH-1", "LOT-1", 4)
    shipments.dispatch_shipment(store, ACTOR, "SH-1")
    drill = recall.start_drill(
        store, ACTOR, "DRILL-1", "lot", "LOT-1", started_at="2026-12-25T09:00:00+00:00"
    )
    assert drill["status"] == "open"
    done = recall.complete_drill(
        store, ACTOR, "DRILL-1", findings="all traced",
        completed_at="2026-12-25T10:30:00+00:00",
    )  # fmt: skip
    assert done["status"] == "completed" and done["elapsed_minutes"] == 90
    assert done["affected_customers"] == 1 and done["quantity_shipped"] == 4
    report = recall.recall_report(store)
    assert report["pass_rate_bp"] == 10_000 and report["slowest_minutes"] == 90


def test_drill_fails_on_unaccounted(store: Store) -> None:
    seed_accepted_lot(store)
    recall.start_drill(store, ACTOR, "DRILL-2", "heat", "H-1")
    done = recall.complete_drill(store, ACTOR, "DRILL-2", findings="nowhere recorded")
    assert done["status"] == "failed" and done["quantity_unaccounted"] == 4
    assert recall.list_drills(store, status="failed")[0]["code"] == "DRILL-2"


def test_list_drills_derives_elapsed_without_refetch(store: Store) -> None:
    seed_accepted_lot(store)
    recall.start_drill(
        store, ACTOR, "DRILL-1", "lot", "LOT-1", started_at="2026-12-25T09:00:00+00:00"
    )
    recall.start_drill(
        store, ACTOR, "DRILL-2", "heat", "H-1", started_at="2026-12-25T11:00:00+00:00"
    )
    recall.complete_drill(
        store, ACTOR, "DRILL-1", findings="traced",
        completed_at="2026-12-25T09:45:00+00:00",
    )  # fmt: skip
    drills = {drill["code"]: drill for drill in recall.list_drills(store)}
    assert drills["DRILL-1"]["elapsed_minutes"] == 45
    assert drills["DRILL-1"]["scope_ref"] == "LOT-1"
    assert drills["DRILL-2"]["elapsed_minutes"] is None
    assert [d["code"] for d in recall.list_drills(store, status="open")] == ["DRILL-2"]
