"""WIP lot ageing report."""

from meltmark import wip_ageing
from meltmark.store import Store


def test_empty_store(store: Store) -> None:
    report = wip_ageing.wip_ageing(store, as_of="2027-02-01")
    assert report["wip_lots"] == 0
    assert report["oldest"] == []
    assert len(report["buckets"]) == 5


def test_no_lots_before_shakeout(poured: Store) -> None:
    report = wip_ageing.wip_ageing(poured, as_of="2027-02-01")
    assert report["wip_lots"] == 0
