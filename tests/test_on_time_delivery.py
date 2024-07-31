"""Customer on-time delivery report."""

from meltmark import on_time_delivery
from meltmark.store import Store


def test_empty_store(store: Store) -> None:
    report = on_time_delivery.on_time_delivery(store)
    assert report["customers"] == []
    assert report["late_lines"] == []
