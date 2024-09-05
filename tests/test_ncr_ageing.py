"""NCR ageing report."""

from meltmark import ncr_ageing
from meltmark.store import Store


def test_empty_store(store: Store) -> None:
    report = ncr_ageing.ncr_ageing(store, as_of="2027-02-01")
    assert report["open"] == 0
    assert report["oldest_open"] == []


def test_foundry_has_no_ncrs(foundry: Store) -> None:
    report = ncr_ageing.ncr_ageing(foundry, as_of="2027-02-01")
    assert report["open"] == 0
    assert report["open_by_severity"] == {}
    assert report["closure_by_disposition"] == []
    assert sum(report["buckets"].values()) == 0
