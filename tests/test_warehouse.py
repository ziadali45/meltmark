"""Finished-goods warehouse: capacity ceilings, staging reservations,
ageing and capacity reporting."""

import pytest

from meltmark import warehouse
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR


def test_bin_capacity_and_status(foundry: Store) -> None:
    bin_row = warehouse.create_bin(foundry, ACTOR, "A-01-1", 100, zone="A", aisle="01", level=1)
    assert bin_row["free_units"] == 100 and bin_row["utilisation_bp"] == 0
    warehouse.create_bin(foundry, ACTOR, "A-01-2", 50, zone="A", aisle="01", level=2)
    assert [b["code"] for b in warehouse.list_bins(foundry, zone="A")] == ["A-01-1", "A-01-2"]
    blocked = warehouse.set_bin_status(foundry, ACTOR, "A-01-2", "blocked")
    assert blocked["status"] == "blocked"
    assert warehouse.set_bin_status(foundry, ACTOR, "A-01-2", "retired")["status"] == "retired"
    with pytest.raises(ConflictError, match="retired"):
        warehouse.set_bin_status(foundry, ACTOR, "A-01-2", "active")
