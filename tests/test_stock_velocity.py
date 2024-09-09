"""Stock movement velocity report."""

from meltmark import stock_velocity
from meltmark.store import Store


def test_empty_store(store: Store) -> None:
    report = stock_velocity.stock_velocity(store)
    assert report["months"] == []
    assert report["busiest_parts"] == []
