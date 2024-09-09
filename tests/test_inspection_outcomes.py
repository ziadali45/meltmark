"""Inspection outcomes by plan report."""

from meltmark import inspection_outcomes
from meltmark.store import Store


def test_empty_store(store: Store) -> None:
    report = inspection_outcomes.inspection_outcomes(store)
    assert report["plans"] == []
    assert report["totals"]["acceptance_bp"] is None


def test_foundry_has_no_plans(foundry: Store) -> None:
    report = inspection_outcomes.inspection_outcomes(foundry)
    assert report["totals"]["plans"] == 0
    assert report["totals"]["open"] == 0
