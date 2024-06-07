"""Weld repairs: workflow gates and acceptance report."""

from pathlib import Path

import pytest

from meltmark import lots, weld_repairs
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _repair(store: Store) -> None:
    lots.shakeout_lot(store, ACTOR, "LOT-1", "M-1", 4)
    weld_repairs.plan_repair(
        store,
        ACTOR,
        "WR-1",
        "LOT-1",
        "shrinkage cavity",
        "WPS-7",
        customer_approved=True,
        planned_on="2027-02-01",
    )


def test_repair_workflow(poured: Store) -> None:
    _repair(poured)
    with pytest.raises(ConflictError, match="not welded"):
        weld_repairs.inspect_repair(poured, ACTOR, "WR-1", "dye penetrant", "pass")
    weld_repairs.record_weld(poured, ACTOR, "WR-1", "welder-3", welded_on="2027-02-02")
    report = weld_repairs.repair_report(poured)
    assert report["awaiting_inspection"] == ["WR-1"]
    row = weld_repairs.inspect_repair(poured, ACTOR, "WR-1", "dye penetrant", "pass")
    assert row["status"] == "accepted"
    assert weld_repairs.repair_report(poured)["acceptance_bp"] == 10_000


def test_bundle_round_trip(poured: Store, tmp_path: Path) -> None:
    _repair(poured)
    fresh = bundle_round_trip(poured, tmp_path)
    try:
        row = weld_repairs.get_repair(fresh, "WR-1")
        assert row["lot_code"] == "LOT-1"
        assert row["customer_approved"] == 1
    finally:
        fresh.close()
