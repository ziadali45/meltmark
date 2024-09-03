"""Quotation conversion report."""

from meltmark import quote_conversion
from meltmark.store import Store


def test_empty_store(store: Store) -> None:
    report = quote_conversion.quote_conversion(store, as_of="2027-02-01")
    assert report["customers"] == []
