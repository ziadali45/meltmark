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


def test_putaway_capacity_and_movements(foundry: Store) -> None:
    warehouse.create_bin(foundry, ACTOR, "B-01", 10, zone="B")
    stock = warehouse.putaway(
        foundry, ACTOR, "FG-1", "PH-100", 8, "B-01", revision="b",
        unit_cost_cents=2500, received_on="2026-11-01",
    )  # fmt: skip
    assert stock["available_units"] == 8 and stock["value_cents"] == 20_000
    assert stock["revision"] == "B" and stock["movements"][0]["kind"] == "putaway"
    assert warehouse.get_bin(foundry, "B-01")["utilisation_bp"] == 8000
    with pytest.raises(ConflictError, match="do not fit"):
        warehouse.putaway(foundry, ACTOR, "FG-2", "PH-100", 3, "B-01")
    warehouse.create_bin(foundry, ACTOR, "B-02", 10)
    warehouse.set_bin_status(foundry, ACTOR, "B-02", "blocked")
    with pytest.raises(ConflictError, match="blocked"):
        warehouse.putaway(foundry, ACTOR, "FG-3", "PH-100", 1, "B-02")
    assert [s["code"] for s in warehouse.list_stock(foundry, part_number="PH-100")] == ["FG-1"]
    assert warehouse.list_stock(foundry, revision="A") == []
