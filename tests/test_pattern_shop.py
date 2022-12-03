import pytest

from meltmark import pattern_shop, tooling
from meltmark.errors import ValidationError
from meltmark.store import Store


def _pattern(store: Store) -> None:
    tooling.create_tooling(store, "sam", "PAT-1", "pattern", "Housing pattern", cavities=4)
    tooling.create_tooling(store, "sam", "CB-1", "core_box", "Housing core box", cavities=2)


def test_profile_storage_and_replacement(store: Store) -> None:
    _pattern(store)
    profiled = pattern_shop.set_profile(
        store,
        "sam",
        "PAT-1",
        storage_location="Rack A3",
        purchase_cost_cents=250_000,
        expected_castings=5_000,
        acquired_on="2026-01-15",
    )
    assert profiled["storage_location"] == "Rack A3"
    assert profiled["profile"]["purchase_cost_cents"] == 250_000
    assert profiled["profile"]["expected_castings"] == 5_000
    moved = pattern_shop.set_profile(store, "sam", "PAT-1", storage_location="Rack B1")
    assert moved["storage_location"] == "Rack B1"
    assert moved["profile"]["purchase_cost_cents"] == 0
    assert pattern_shop.tool_profile(store, "CB-1")["profile"] is None
    by_location = pattern_shop.list_by_location(store)
    assert [(row["code"], row["storage_location"]) for row in by_location] == [
        ("CB-1", ""),
        ("PAT-1", "Rack B1"),
    ]
    assert [row["code"] for row in pattern_shop.list_by_location(store, "Rack B1")] == ["PAT-1"]
    with pytest.raises(ValidationError, match="expected castings"):
        pattern_shop.set_profile(store, "sam", "PAT-1", expected_castings=0)
    with pytest.raises(ValidationError, match="purchase cost"):
        pattern_shop.set_profile(store, "sam", "PAT-1", purchase_cost_cents=-1)
