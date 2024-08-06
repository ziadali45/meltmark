"""Mold yield by pattern report."""

from meltmark import mold_yield
from meltmark.store import Store


def test_empty_store(store: Store) -> None:
    report = mold_yield.mold_yield(store)
    assert report["patterns"] == []
    assert report["overall_yield_bp"] is None
