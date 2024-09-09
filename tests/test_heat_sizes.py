"""Heat size distribution report."""

from meltmark import heat_sizes
from meltmark.store import Store


def test_empty_store(store: Store) -> None:
    assert heat_sizes.heat_sizes(store)["furnaces"] == []


def test_unpoured_heat_excluded(foundry: Store) -> None:
    # H-1 is planned with charge but no pour outcome recorded.
    assert heat_sizes.heat_sizes(foundry)["furnaces"] == []
