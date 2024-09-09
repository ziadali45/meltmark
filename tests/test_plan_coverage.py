"""Inspection plan coverage report."""

from meltmark import plan_coverage
from meltmark.store import Store


def test_empty_store(store: Store) -> None:
    report = plan_coverage.plan_coverage(store)
    assert report["live_part_numbers"] == 0
    assert report["coverage_bp"] is None


def test_seeded_part_uncovered(foundry: Store) -> None:
    report = plan_coverage.plan_coverage(foundry)
    assert report["live_part_numbers"] == 1
    assert report["covered_part_numbers"] == 0
    assert report["uncovered"][0]["part_number"] == "PH-100"
