"""Traceability completeness gaps."""

from meltmark import lots, traceability
from meltmark.store import Store
from seed import ACTOR


def test_lot_gaps_named(poured: Store) -> None:
    lots.shakeout_lot(poured, ACTOR, "LOT-1", "M-1", 4)
    report = traceability.completeness_report(poured)
    assert report["lots"] == 1
    gap = report["gaps"][0]
    assert gap["lot_code"] == "LOT-1"
    assert "inspection" in gap["missing"]


def test_empty_store(store: Store) -> None:
    report = traceability.completeness_report(store)
    assert report["lots"] == 0
    assert report["completeness_bp"] is None
