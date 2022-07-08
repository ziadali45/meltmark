import pytest

from meltmark import heats, ladles, molds, pouring, returns
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, seed_foundry


def _completed_pour(store: Store) -> None:
    seed_foundry(store, melt_heat=True)
    ladles.create_ladle(store, ACTOR, "L-1", "Ladle 1", 500_000)
    ladles.record_preheat(store, ACTOR, "L-1", 900)
    molds.create_mold(store, ACTOR, "M-1", "ORD-1")
    molds.allocate_mold(store, ACTOR, "M-1", "H-1")
    pouring.start_pour(store, ACTOR, "P-1", "H-1", "L-1", temp_c=1420)
    pouring.pour_mold(store, ACTOR, "P-1", "M-1")
    pouring.complete_pour(store, ACTOR, "P-1", leftover_g=30_000)
    heats.create_heat(store, ACTOR, "H-2", "F1", "GJL250")


def test_returns_available_and_charged(store: Store) -> None:
    _completed_pour(store)
    rows = returns.list_returns(store)
    assert rows == [
        {
            "pour_code": "P-1",
            "heat_code": "H-1",
            "alloy_code": "GJL250",
            "leftover_g": 30_000,
            "consumed_g": 0,
            "available_g": 30_000,
        }
    ]
    result = returns.use_returns(store, ACTOR, "P-1", "H-2", 12_000)
    assert result["available_g"] == 18_000
    heat = heats.get_heat(store, "H-2")
    assert heat["charge"][0]["kind"] == "returns"
    assert heat["charge"][0]["description"] == "Returns from pour P-1 (heat H-1)"
    assert heat["charge_mass_g"] == 12_000
    with pytest.raises(ConflictError, match="18000 g of returns available"):
        returns.use_returns(store, ACTOR, "P-1", "H-2", 18_001)
    returns.use_returns(store, ACTOR, "P-1", "H-2", 18_000)
    assert returns.available_g(store, "P-1") == 0
    assert returns.list_returns(store, alloy_code="GJL250")[0]["consumed_g"] == 30_000
    assert returns.list_returns(store, alloy_code="OTHER") == []


def test_returns_rejections(store: Store) -> None:
    seed_foundry(store, melt_heat=True)
    ladles.create_ladle(store, ACTOR, "L-1", "Ladle 1", 500_000)
    ladles.record_preheat(store, ACTOR, "L-1", 900)
    pouring.start_pour(store, ACTOR, "P-1", "H-1", "L-1")
    heats.create_heat(store, ACTOR, "H-2", "F1", "GJL250")
    with pytest.raises(ConflictError, match="no returns yet"):
        returns.use_returns(store, ACTOR, "P-1", "H-2", 1_000)
    assert returns.available_g(store, "P-1") == 0
