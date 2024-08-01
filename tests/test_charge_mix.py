"""Charge mix composition report."""

from meltmark import charge_mix
from meltmark.store import Store


def test_empty_store(store: Store) -> None:
    assert charge_mix.charge_mix(store)["alloys"] == []
