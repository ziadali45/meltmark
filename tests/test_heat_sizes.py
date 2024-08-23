"""Heat size distribution report."""

from meltmark import heat_sizes
from meltmark.store import Store


def test_empty_store(store: Store) -> None:
    assert heat_sizes.heat_sizes(store)["furnaces"] == []
