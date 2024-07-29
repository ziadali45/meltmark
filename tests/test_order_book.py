"""Order book due-date risk report."""

from meltmark import order_book
from meltmark.store import Store


def test_empty_store(store: Store) -> None:
    report = order_book.order_book(store, as_of="2027-02-01")
    assert report["live_orders"] == 0
    assert report["overdue"] == []


def test_seeded_order_in_book(foundry: Store) -> None:
    report = order_book.order_book(foundry, as_of="2027-02-01")
    assert report["live_orders"] == 1
    total_castings = sum(bucket["castings"] for bucket in report["buckets"])
    assert total_castings == 40
