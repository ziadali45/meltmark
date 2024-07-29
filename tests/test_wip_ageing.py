"""WIP lot ageing report."""

from meltmark import wip_ageing
from meltmark.store import Store


def test_empty_store(store: Store) -> None:
    report = wip_ageing.wip_ageing(store, as_of="2027-02-01")
    assert report["wip_lots"] == 0
    assert report["oldest"] == []
    assert len(report["buckets"]) == 5
