"""Moulding line balancing: takt, bottleneck, capacity, efficiency,
parallel units, station rules and bundle round trip."""

from pathlib import Path

import pytest

from meltmark import line_balance
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _line(store: Store) -> None:
    # 450 - 30 = 420 available minutes = 25,200 seconds.
    line_balance.create_line(store, ACTOR, "ML-1", "Main moulding line")
    line_balance.add_station(store, ACTOR, "ST-1", "ML-1", 1, "sand_fill", 60)
    line_balance.add_station(store, ACTOR, "ST-2", "ML-1", 2, "compaction", 90, operators=2)
    line_balance.add_station(store, ACTOR, "ST-3", "ML-1", 3, "core_setting", 120, parallel_units=2)
    line_balance.add_station(store, ACTOR, "ST-4", "ML-1", 4, "closing", 45)


def test_balance_arithmetic(store: Store) -> None:
    _line(store)
    result = line_balance.balance(store, "ML-1", 300)
    assert result["available_minutes"] == 420
    assert result["takt_milli_seconds"] == 84_000  # 25,200s / 300
    # Effective cycles: 60, 90, 60 (120/2), 45 -> bottleneck compaction.
    assert result["bottleneck_station"] == "ST-2"
    assert result["capacity_molds_per_shift"] == 280  # 25,200 / 90
    assert result["meets_demand"] is False
    assert result["shortfall_molds"] == 20
    # Efficiency: (60+90+60+45) / (4*90) = 255/360 = 7083bp
    assert result["balance_efficiency_bp"] == 7083
    assert result["operators"] == 5
    loads = {s["code"]: s["load_bp"] for s in result["stations"]}
    assert loads["ST-2"] == 90_000 * 10_000 // 84_000
    assert [s["code"] for s in result["stations"] if s["over_takt"]] == ["ST-2"]


def test_balance_meets_lower_demand(store: Store) -> None:
    _line(store)
    result = line_balance.balance(store, "ML-1", 280)
    assert result["meets_demand"] is True
    assert result["shortfall_molds"] == 0


def test_line_and_station_rules(store: Store) -> None:
    with pytest.raises(ValidationError, match="planned downtime"):
        line_balance.create_line(store, ACTOR, "ML-X", "Bad", 450, 450)
    _line(store)
    with pytest.raises(ConflictError, match="already has a station at 2"):
        line_balance.add_station(store, ACTOR, "ST-9", "ML-1", 2, "inspection", 30)
    line_balance.create_line(store, ACTOR, "ML-2", "Empty line")
    with pytest.raises(ConflictError, match="no stations"):
        line_balance.balance(store, "ML-2", 100)
    with pytest.raises(ValidationError, match="demand"):
        line_balance.balance(store, "ML-1", 0)


def test_line_report(store: Store) -> None:
    _line(store)
    line_balance.create_line(store, ACTOR, "ML-2", "Empty line")
    report = line_balance.line_report(store, 300)
    assert report["total_capacity"] == 280
    assert report["without_stations"] == ["ML-2"]
    assert report["lines"][0]["line_code"] == "ML-1"


def test_bundle_round_trip(store: Store, tmp_path: Path) -> None:
    _line(store)
    fresh = bundle_round_trip(store, tmp_path)
    try:
        restored = line_balance.get_line(fresh, "ML-1")
        assert len(restored["stations"]) == 4
        assert line_balance.balance(fresh, "ML-1", 300)["capacity_molds_per_shift"] == 280
    finally:
        fresh.close()
