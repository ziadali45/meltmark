"""Inspection outcomes by plan report."""

from meltmark import inspection_outcomes
from meltmark.store import Store


def test_empty_store(store: Store) -> None:
    report = inspection_outcomes.inspection_outcomes(store)
    assert report["plans"] == []
    assert report["totals"]["acceptance_bp"] is None
