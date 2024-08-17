"""Core shop monthly trend report."""

from meltmark import core_trend
from meltmark.store import Store


def test_empty_store(store: Store) -> None:
    assert core_trend.core_trend(store)["months"] == []
