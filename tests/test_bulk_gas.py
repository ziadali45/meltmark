"""Bulk gas: arithmetic level, overfill and over-consumption
refused, reorder flagging, bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import bulk_gas
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, restored


def _tank(store: Store) -> None:
    bulk_gas.create_tank(store, ACTOR, "GT-1", "Oxygen tank", "oxygen", 10000, reorder_litres=2000)


def test_level_is_deliveries_minus_consumption(foundry: Store) -> None:
    _tank(foundry)
    bulk_gas.record_event(
        foundry, ACTOR, "GE-1", "GT-1", "delivery", 8000,
        cost_cents=90000, event_on="2026-12-01",
    )  # fmt: skip
    tank = bulk_gas.record_event(
        foundry, ACTOR, "GE-2", "GT-1", "consumption", 6500, event_on="2026-12-10"
    )
    assert tank["level_litres"] == 1500
    assert tank["level_bp"] == 1500
    assert tank["below_reorder"] is True
    assert tank["delivery_cost_cents"] == 90000


def test_overfill_and_overconsumption_refused(foundry: Store) -> None:
    _tank(foundry)
    with pytest.raises(ConflictError, match="overfills"):
        bulk_gas.record_event(foundry, ACTOR, "GE-1", "GT-1", "delivery", 10001)
    bulk_gas.record_event(foundry, ACTOR, "GE-2", "GT-1", "delivery", 3000)
    with pytest.raises(ConflictError, match="exceeds level"):
        bulk_gas.record_event(foundry, ACTOR, "GE-3", "GT-1", "consumption", 3001)


def test_signed_adjustment_keeps_level_in_tank(foundry: Store) -> None:
    _tank(foundry)
    bulk_gas.record_event(foundry, ACTOR, "GE-1", "GT-1", "delivery", 3000)
    tank = bulk_gas.record_event(
        foundry, ACTOR, "GE-2", "GT-1", "adjustment", -250, notes="stocktake"
    )
    assert tank["level_litres"] == 2750
    with pytest.raises(ConflictError, match="outside"):
        bulk_gas.record_event(foundry, ACTOR, "GE-3", "GT-1", "adjustment", -3000)


def test_report_by_gas_and_reorder(foundry: Store) -> None:
    _tank(foundry)
    bulk_gas.create_tank(foundry, ACTOR, "GT-2", "Argon tank", "argon", 5000, reorder_litres=500)
    bulk_gas.record_event(foundry, ACTOR, "GE-1", "GT-2", "delivery", 4000, cost_cents=60000)
    report = bulk_gas.gas_report(foundry)
    assert [entry["code"] for entry in report["below_reorder"]] == ["GT-1"]
    assert report["by_gas"] == [
        {"gas": "argon", "level_litres": 4000, "consumed_litres": 0, "cost_cents": 60000},
        {"gas": "oxygen", "level_litres": 0, "consumed_litres": 0, "cost_cents": 0},
    ]


def test_bulk_gas_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _tank(foundry)
    bulk_gas.record_event(foundry, ACTOR, "GE-1", "GT-1", "delivery", 8000, cost_cents=90000)
    bulk_gas.record_event(foundry, ACTOR, "GE-2", "GT-1", "consumption", 1000)
    with restored(foundry, tmp_path) as fresh:
        tank = bulk_gas.get_tank(fresh, "GT-1")
        assert tank["level_litres"] == 7000
        assert tank["below_reorder"] is False
