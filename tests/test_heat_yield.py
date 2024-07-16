"""Heat yield report."""

from meltmark import heat_yield
from meltmark.store import Store


def test_empty_store(store: Store) -> None:
    report = heat_yield.heat_yield(store)
    assert report["heats"] == []
    assert report["overall_yield_bp"] is None
