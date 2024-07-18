"""Campaign summary report."""

from meltmark import campaign_summary
from meltmark.store import Store


def test_empty_store(store: Store) -> None:
    report = campaign_summary.campaign_summary(store)
    assert report["campaigns"] == []
    assert report["average_heats_per_campaign"] is None
