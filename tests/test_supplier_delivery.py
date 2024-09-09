"""Supplier delivery adherence report."""

from meltmark import supplier_delivery
from meltmark.store import Store


def test_empty_store(store: Store) -> None:
    report = supplier_delivery.supplier_delivery(store, as_of="2027-02-01")
    assert report["suppliers"] == []
    assert report["late_lines"] == []
